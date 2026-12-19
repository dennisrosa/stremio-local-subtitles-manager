import os
import re
import uuid
import time
import argparse
import threading
from collections import Counter
from urllib.parse import quote, urlsplit
from flask import Flask, jsonify, request, send_from_directory, render_template
from flask_cors import CORS
from werkzeug.utils import secure_filename
import logging
import shutil

try:  # package import (`slsm-server`, `import slsm`)
    from .version import __version__
except ImportError:  # pragma: no cover - allows `python slsm/server.py`
    from version import __version__

try:  # package import (`slsm-server`, `import slsm`)
    from .languages import (
        DEFAULT_LANGUAGE,
        LANGUAGE_COUNTRIES,
        detect_language,
        resolve_language,
    )
except ImportError:  # pragma: no cover - allows `python slsm/server.py`
    from languages import (
        DEFAULT_LANGUAGE,
        LANGUAGE_COUNTRIES,
        detect_language,
        resolve_language,
    )

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger('stremio_addon')

SUBTITLE_EXTENSIONS = ('.srt', '.vtt', '.ass', '.ssa')
STAGING_TTL_SECONDS = 24 * 60 * 60
MAX_UPLOAD_BYTES = 50 * 1024 * 1024

# Stremio sends IDs such as `tt0133093` or `tt0944947:1:1`.
VIDEO_ID_RE = re.compile(r'^(tt\d+)(?::(\d+))?(?::(\d+))?$')
# The same ID appears as `tt0944947_1_1` in the direct subtitle URL.
DIRECT_ID_RE = re.compile(r'^(tt\d+)(?:_(\d+))?(?:_(\d+))?$')

# Stremio sends `filename=...&videoSize=...&videoHash=...`. The filename may
# contain a literal (or decoded) `&`, so split only before known keys.
_EXTRA_SPLIT_RE = re.compile(r'&(?=(?:filename|videoSize|videoHash)=)')


def _parse_extra(extra):
    info = {}
    for part in _EXTRA_SPLIT_RE.split(extra or ''):
        if '=' in part:
            key, value = part.split('=', 1)
            info[key] = value
    return info

# Memória de Staging em memória RAM do module level
staging_list = []
staging_lock = threading.Lock()


def _storage_root(storage_path):
    return os.path.realpath(os.path.abspath(storage_path))


def _safe_join(storage_path, relative_path):
    """Resolve ``relative_path`` under the storage root.

    Returns the absolute path, or ``None`` when it escapes the storage,
    points at the storage root itself or is invalid. ``realpath`` plus
    ``commonpath`` rejects siblings that share a prefix (``C:\\data`` vs
    ``C:\\data_evil``), unlike a plain ``startswith`` check.
    """
    root = _storage_root(storage_path)
    try:
        target = os.path.realpath(os.path.join(root, relative_path))
    except (OSError, ValueError):
        return None
    root_cmp = os.path.normcase(root)
    target_cmp = os.path.normcase(target)
    try:
        common = os.path.commonpath([root_cmp, target_cmp])
    except ValueError:  # different drives on Windows
        return None
    if common != root_cmp or target_cmp == root_cmp:
        return None
    return target


def _safe_target(storage_path, target_dir):
    """Validate an absolute path (e.g. a staged target_dir) against the storage."""
    try:
        relative = os.path.relpath(target_dir, _storage_root(storage_path))
    except ValueError:
        return None
    return _safe_join(storage_path, relative)


def _relative_parts(relative_path):
    return [part for part in relative_path.replace('\\', '/').split('/') if part not in ('', '.')]


def _is_media_path(relative_path):
    """Media paths are ``movies/{id}`` or ``series/{id}/...``, never the root or a base folder."""
    parts = _relative_parts(relative_path)
    return len(parts) >= 2 and parts[0] in ('movies', 'series')


def _prune_staging_locked():
    """Drop staging entries older than the TTL. The caller must hold ``staging_lock``."""
    cutoff = time.time() - STAGING_TTL_SECONDS
    staging_list[:] = [item for item in staging_list if item.get('detected_at', 0) >= cutoff]


def _parse_video_id(media_id):
    match = VIDEO_ID_RE.match(media_id or '')
    if not match:
        return None
    season = int(match.group(2)) if match.group(2) is not None else None
    episode = int(match.group(3)) if match.group(3) is not None else None
    return match.group(1), season, episode


def create_app(storage_path, default_lang=DEFAULT_LANGUAGE):
    app = Flask(__name__)
    CORS(app)
    app.config['MAX_CONTENT_LENGTH'] = MAX_UPLOAD_BYTES

    default_lang = resolve_language(default_lang)
    os.makedirs(storage_path, exist_ok=True)

    @app.before_request
    def log_request_info():
        # Responder imediatamente requisições OPTIONS (preflight CORS / Private Network Access)
        if request.method == 'OPTIONS':
            response = app.make_default_options_response()
            response.headers['Access-Control-Allow-Origin'] = '*'
            response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS, DELETE, PUT'
            response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
            response.headers['Access-Control-Allow-Private-Network'] = 'true'
            return response
        logger.info(f"REQUEST [{request.remote_addr}] -> {request.method} {request.url}")

    @app.after_request
    def add_cors_headers(response):
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS, DELETE, PUT'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
        response.headers['Access-Control-Allow-Private-Network'] = 'true'
        return response

    @app.route('/')
    @app.route('/configure')
    def index():
        import socket
        lan_ip = "127.0.0.1"
        try:
            # Tenta descobrir o IP da interface de rede ativa fazendo um connect UDP 'fake'
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            lan_ip = s.getsockname()[0]
            s.close()
        except OSError:
            pass
        # Use the port the request came in on, so --port is reflected in the modal.
        port = urlsplit(request.host_url).port
        suffix = f":{port}" if port and port not in (80, 443) else ""
        local_url = f"http://localhost{suffix}"
        remote_url = f"http://{lan_ip}{suffix}"
        return render_template(
            'index.html',
            lang_countries=LANGUAGE_COUNTRIES,
            local_url=local_url,
            remote_url=remote_url,
        )

    @app.route('/favicon.ico')
    def favicon():
        return send_from_directory(
            os.path.join(app.root_path, 'static'),
            'favicon.ico',
            mimetype='image/vnd.microsoft.icon',
        )

    @app.route('/manifest.json')
    def get_manifest():
        manifest = {
            "id": "com.local.subtitles.manager",
            "version": __version__,
            "name": "Stremio Local Subtitles Manager",
            "description": "Remote manager for local subtitles. Reinstall the add-on if the IP changes.",
            "idPrefixes": ["tt"],
            "logo": "https://dennisrosa.github.io/stremio-local-subtitles-manager/img/logo.png",
            "resources": ["subtitles"],
            "stremioAddonsConfig": {
                "issuer": "https://stremio-addons.net",
                "signature": "eyJhbGciOiJkaXIiLCJlbmMiOiJBMTI4Q0JDLUhTMjU2In0..UmXkHkzLsbviSTx2HvLTEA.bfb8OlwdgRTGP0MXimDV58XTKMfmRw1PNty0UIrfSBAYg5OenilMiZCOWlT8332a0CaRGahkhbFB6BuQyCF6A7lm5g5PRTLs5fy2vlb0SLhWHnyFKAPmXxu9YSvdd2bY.WpiTTjA4vSHzppgAI8rRUg"
            },
            "types": ["movie", "series"],
            "catalogs": [],
            "behaviorHints": {
                "configurable": True,
                "configurationRequired": False
            }
        }
        response = jsonify(manifest)
        response.headers['Content-Type'] = 'application/json'
        return response

    @app.route('/subtitles/<media_type>/<media_id>.json')
    @app.route('/subtitles/<media_type>/<media_id>/<extra>.json')
    def get_subtitles(media_type, media_id, extra=None):
        logger.info(f"Busca de Legenda (Stremio): type={media_type}, id={media_id}, extra={extra}")

        parsed = _parse_video_id(media_id)
        if parsed is None:
            logger.warning(f"-> ID inválido recebido do Stremio: {media_id!r}. Requisição ignorada.")
            return jsonify({"subtitles": []})
        movie_id, season, episode = parsed

        if media_type == 'movie':
            target_dir = os.path.join(storage_path, 'movies', movie_id)
        elif season is not None and episode is not None:
            target_dir = os.path.join(storage_path, 'series', movie_id, f"season_{season:02d}", f"episode_{episode:02d}")
        else:
            target_dir = os.path.join(storage_path, 'series', movie_id)

        target_dir_abs = os.path.abspath(target_dir)

        # Verifica se os arquivos de fato existem localmente
        files_found = []
        if os.path.exists(target_dir_abs):
            for f in os.listdir(target_dir_abs):
                if f.lower().endswith(SUBTITLE_EXTENSIONS):
                    files_found.append(f)

        if files_found:
            logger.info(f"-> SUCESSO: Foram encontradas {len(files_found)} legendas em {target_dir_abs}")
            detected = {file: detect_language(file) or default_lang for file in files_found}
            lang_counts = Counter(detected.values())
            subtitles_data = []
            for file in sorted(files_found):
                lang_code = detected[file]
                entry = {
                    "id": file,
                    "url": (
                        f"{request.host_url}direct_subtitle/{media_type}/"
                        f"{quote(media_id.replace(':', '_'))}/{quote(file)}"
                    ),
                    "lang": lang_code,
                }
                # Stremio shows `label` instead of the language name; use the
                # file name only when it is needed to tell same-language tracks apart.
                if lang_counts[lang_code] > 1:
                    entry["label"] = file
                subtitles_data.append(entry)
            return jsonify({"subtitles": subtitles_data})

        extra_info = _parse_extra(extra)

        with staging_lock:
            _prune_staging_locked()
            existing = next(
                (
                    s for s in staging_list
                    if s.get('media_id') == movie_id
                    and s.get('season') == season
                    and s.get('episode') == episode
                ),
                None,
            )
            if existing:
                # A later request may carry filename/videoHash the first one lacked.
                existing['extra_info'].update(extra_info)
                existing['target_dir'] = target_dir_abs
                logger.info(f"-> NÃO ENCONTRADO localmente (pendência de {movie_id} já no Staging, metadados atualizados).")
            else:
                staging_list.append({
                    "id": str(uuid.uuid4()),
                    "type": media_type,
                    "media_id": movie_id,
                    "season": season,
                    "episode": episode,
                    "target_dir": target_dir_abs,
                    "detected_at": int(time.time()),
                    "extra_info": extra_info,
                })
                logger.warning(f"-> NÃO ENCONTRADO localmente. Requisição para a criação da base de {movie_id} adicionada ao Staging.")

        return jsonify({"subtitles": []})

    @app.route('/staged', methods=['GET'])
    def get_staged():
        with staging_lock:
            _prune_staging_locked()
            pending = [
                dict(item, extra_info=dict(item.get('extra_info', {})))
                for item in staging_list
            ]
        return jsonify({"pending": pending})

    @app.route('/staged/<req_id>', methods=['DELETE'])
    def cancel_staged(req_id):
        with staging_lock:
            before = len(staging_list)
            staging_list[:] = [s for s in staging_list if s['id'] != req_id]
            removed = before - len(staging_list)
        if not removed:
            return jsonify({"error": "Not found in staging"}), 404
        logger.info(f"-> CANCELADO: pendência {req_id} removida do Staging.")
        return jsonify({"status": "ok"})

    @app.route('/staged/all', methods=['DELETE'])
    def clear_staged():
        with staging_lock:
            staging_list.clear()
        logger.info("-> TODAS as pendencias do Staging foram esvaziadas globalmente via UI.")
        return jsonify({"status": "ok", "message": "Queue cleared"}), 200

    @app.route('/authorize/<req_id>', methods=['POST'])
    def authorize_staged(req_id):
        with staging_lock:
            _prune_staging_locked()
            item = next((s for s in staging_list if s['id'] == req_id), None)
            if not item:
                return jsonify({"error": "Not found in staging"}), 404

            target = _safe_target(storage_path, item['target_dir'])
            if target is None:
                return jsonify({"error": "Caminho inválido"}), 400

            try:
                os.makedirs(target, exist_ok=True)
            except OSError as exc:
                logger.error(f"-> FALHA AO AUTORIZAR {target}: {exc}")
                return jsonify({"error": str(exc)}), 500

            staging_list[:] = [s for s in staging_list if s['id'] != req_id]
        logger.info(f"-> AUTORIZADO: Pasta {target} física foi criada.")
        return jsonify({"status": "ok"})

    @app.route('/authorize/all', methods=['POST'])
    def authorize_all():
        created = []
        failed = []
        with staging_lock:
            _prune_staging_locked()
            for item in list(staging_list):
                target = _safe_target(storage_path, item['target_dir'])
                if target is None:
                    failed.append({"id": item['id'], "target_dir": item['target_dir'], "error": "Caminho inválido"})
                    continue
                try:
                    os.makedirs(target, exist_ok=True)
                    created.append(item['id'])
                except OSError as exc:
                    logger.error(f"-> FALHA AO AUTORIZAR {target}: {exc}")
                    failed.append({"id": item['id'], "target_dir": item['target_dir'], "error": str(exc)})

            created_ids = set(created)
            staging_list[:] = [s for s in staging_list if s['id'] not in created_ids]

        logger.info(f"-> AUTORIZAÇÃO EM LOTE: {len(created)} pastas criadas, {len(failed)} falharam.")
        return jsonify({
            "status": "ok" if not failed else "partial",
            "created": len(created),
            "failed": failed,
        })

    @app.route('/directories', methods=['GET'])
    def list_created_directories():
        valid_dirs = []
        for base in ['movies', 'series']:
            base_path = os.path.join(storage_path, base)
            if os.path.exists(base_path):
                for root, d_names, f_names in os.walk(base_path):
                    rel_path = os.path.relpath(root, storage_path).replace('\\', '/')
                    if rel_path == base:
                        continue

                    parts = rel_path.split('/')
                    if base == 'series' and len(parts) < 4:
                        continue

                    # Unix timestamp of the folder, used to show the newest media first.
                    try:
                        added_at = int(os.path.getmtime(root))
                    except OSError:
                        added_at = 0

                    metadata = {
                        "path": rel_path,
                        "type": base[:-1],
                        "media_id": parts[1],
                        "added_at": added_at,
                    }

                    if base == 'series' and len(parts) >= 4:
                        # Malformed folders must not break the whole listing.
                        season_match = re.fullmatch(r'season_(\d+)', parts[2])
                        episode_match = re.fullmatch(r'episode_(\d+)', parts[3])
                        if season_match:
                            metadata["season"] = season_match.group(1)
                        if episode_match:
                            metadata["episode"] = episode_match.group(1)

                    subs = []
                    for f in sorted(f_names):
                        if f.lower().endswith(SUBTITLE_EXTENSIONS):
                            subs.append({
                                "filename": f,
                                "lang": detect_language(f) or default_lang,
                            })

                    metadata["subtitles"] = subs
                    valid_dirs.append(metadata)

        # Newest folders first; the path breaks ties so the order stays stable.
        valid_dirs.sort(key=lambda x: (x["added_at"], x["path"]), reverse=True)
        return jsonify({"directories": valid_dirs})

    @app.route('/directory/<path:dir_path>', methods=['DELETE'])
    def delete_directory(dir_path):
        if not _is_media_path(dir_path):
            return jsonify({"error": "Caminho inválido"}), 400
        target_abs = _safe_join(storage_path, dir_path)
        if target_abs is None:
            return jsonify({"error": "Caminho inválido"}), 400

        if os.path.exists(target_abs) and os.path.isdir(target_abs):
            try:
                shutil.rmtree(target_abs)
                logger.info(f"-> DELETE DE SUCESSO: O diretório em folha {target_abs} foi explodido junto à todas suas legendas associadas.")
                return jsonify({"status": "ok"})
            except OSError as e:
                return jsonify({"error": str(e)}), 500
        return jsonify({"error": "Diretório não encontrado ou inexistente"}), 404

    @app.route('/upload', methods=['POST'])
    def perform_upload():
        if 'file' not in request.files:
            return jsonify({"error": "Arquivo não providenciado"}), 400

        file = request.files['file']
        target_rel = request.form.get('target_dir')
        if not file or file.filename == '':
            return jsonify({"error": "Nome de arquivo vazio"}), 400
        if not target_rel:
            return jsonify({"error": "Destino não informado"}), 400

        if not file.filename.lower().endswith(SUBTITLE_EXTENSIONS):
            return jsonify({"error": "Restrito a arquivos de legenda (.srt, .vtt, .ass, .ssa)"}), 400

        if not _is_media_path(target_rel):
            return jsonify({"error": "Destino inválido"}), 400
        target_abs = _safe_join(storage_path, target_rel)
        if target_abs is None:
            return jsonify({"error": "Caminho inválido"}), 400

        if not os.path.isdir(target_abs):
            return jsonify({"error": "Caminho root estipulado não se encontra criado fisicamente (400 Bad Request)"}), 400

        filename = secure_filename(file.filename)
        if not filename or not filename.lower().endswith(SUBTITLE_EXTENSIONS):
            return jsonify({"error": "Nome de arquivo inválido"}), 400

        dest = os.path.join(target_abs, filename)
        if os.path.exists(dest):
            return jsonify({
                "error": f"O arquivo {filename} já existe nessa pasta.",
                "code": "duplicate_file",
                "existing": filename,
            }), 409

        uploaded_lang = detect_language(filename) or default_lang
        try:
            existing_files = sorted(os.listdir(target_abs))
        except OSError as exc:
            return jsonify({"error": f"Falha ao ler a pasta de destino: {exc}"}), 500
        for existing in existing_files:
            if not existing.lower().endswith(SUBTITLE_EXTENSIONS):
                continue
            if (detect_language(existing) or default_lang) == uploaded_lang:
                return jsonify({
                    "error": f"Já existe uma legenda em {uploaded_lang} nesta pasta ({existing}).",
                    "code": "duplicate_language",
                    "lang": uploaded_lang,
                    "existing": existing,
                }), 409

        try:
            file.save(dest)
        except OSError as exc:
            return jsonify({"error": f"Falha ao salvar o arquivo: {exc}"}), 500
        logger.info(f"-> UPLOAD DE SUCESSO: Arquivo {filename} populou a pasta local -> {dest}")

        return jsonify({"status": "ok", "message": "Uploaded successfully to " + filename})

    @app.route('/direct_subtitle/<media_type>/<media_id>/<filename>')
    def serve_direct_subtitle(media_type, media_id, filename):
        match = DIRECT_ID_RE.match(media_id)
        if not match:
            return jsonify({"error": "ID inválido"}), 400
        movie_id = match.group(1)
        season = int(match.group(2)) if match.group(2) is not None else None
        episode = int(match.group(3)) if match.group(3) is not None else None

        if media_type == 'movie':
            target_dir = os.path.join(storage_path, 'movies', movie_id)
        elif season is not None and episode is not None:
            target_dir = os.path.join(storage_path, 'series', movie_id, f"season_{season:02d}", f"episode_{episode:02d}")
        else:
            return jsonify({"error": "Temporada e episódio são obrigatórios para séries"}), 400

        return send_from_directory(os.path.abspath(target_dir), filename)

    return app


def main():
    parser = argparse.ArgumentParser(description="SLSM - Stremio Local Subtitles Manager")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host/IP local ou externo para parear o servidor")
    parser.add_argument("--port", type=int, default=3001, help="Porta para rodar o servidor web")
    parser.add_argument("--storage-path", type=str, default="./subtitles_data", help="Caminho recursivo raiz para gerenciar e armazenar the legendas")
    parser.add_argument("--default-lang", type=str, default=DEFAULT_LANGUAGE, help="Idioma assumido quando o nome do arquivo nao traz uma tag (default: eng)")

    args = parser.parse_args()

    try:
        default_lang = resolve_language(args.default_lang)
    except ValueError as exc:
        parser.error(str(exc))

    logger.info(f"Iniciando SLSM Server no Host {args.host}:{args.port} | Pasta local storage principal fixada em: {os.path.abspath(args.storage_path)}")
    logger.info(f"Idioma padrao para legendas sem tag: {default_lang}")

    # Debug False for running as package daemon safely
    app = create_app(args.storage_path, default_lang=default_lang)
    app.run(host=args.host, port=args.port, debug=False)
    #app.run(ssl_context='adhoc', host=args.host, port=args.port, debug=False)

if __name__ == '__main__':
    main()
