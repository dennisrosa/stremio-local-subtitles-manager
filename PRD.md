# Product Requirements Document (PRD) – Versão 3.1
**Stremio Local Subtitles Manager – Python + Flask**
*(Com Staging Automático via Stremio, Criação Autorizada de Pastas e Upload Posterior)*

> Versão 3.1 reconciliada com a implementação atual (dez/2026): staging com TTL, cancelamento individual, upload com validações, confinamento de caminhos, UI com ordenação e pacote publicado na PyPI.

## 1. Executive Summary
**Product Name:** Stremio Local Subtitles Manager – com controle de estrutura e permissão

**Goal:**
Desenvolver um servidor web local (Python/Flask) que intercepta as chamadas de busca de legendas do Stremio. Na requisição, se a legenda já existir salva no disco, ela é devolvida. Se não existir, a API **não aciona nenhum file upload** naquele momento. Em vez disso, ela registra essa busca de usuário (identificando filme/série, temporada e episódio) em uma área de "staging" em memória. O mantenedor do servidor (usuário/admin) pode então acessar uma interface separada, **autorizar** a criação das estruturas em pasta de toda essa demanda orgânica e, somente após a respectiva infraestrutura em disco estar devidamente criada, realizar através da aplicação web o **upload** da legenda em si, que já cairá no local autorizado e organizado previamente.

**Target Users:**
Usuários avançados e administradores de repositório que desejam captar automaticamente a demanda sobre quais mídias estão sendo consumidas no Stremio e precisam de legendas.

**Value Proposition:**
* Acervo gerado sob demanda: O próprio Stremio alimenta organicamente a fila de *staging* apenas através de consumidores da casa buscando assistir filmes no sofá.
* Controle rigoroso: zero pastas criadas ou arquivos salvos até o administrador intervir no Web UI validando o que realmente deverá ser aceito.
* Desacoplamento estrutural temporal (Stremio busca -> Admin descobre que alguém quer tal filme e Autoriza os diretórios base -> Admin Upa a legenda).

## 2. Escopo
### In Scope:
* Add-on Stremio integrado diretamente pelas rotas de recursos (`GET /subtitles/...`) como provedor.
* Geração do registro em **staging automático** em memória contendo metadados base (tipo, imdb_id, temporada/episódio) **e parâmetros estendidos da mídia** injetados nativamente pelo player no parâmetro `extra` (`filename`, `videoSize`, `videoHash`), que identificam a *Release* exata tentada na televisão. Requisições repetidas da mesma mídia **atualizam** esses metadados em vez de duplicar o item.
* Expiração automática de pendências após **24 horas** e remoção individual de pendências.
* Endpoints: `GET /staged`, `POST /authorize/<id>`, `POST /authorize/all`, `DELETE /staged/all` e `DELETE /staged/<id>`.
* Endpoint e formulário HTML para **upload prático com checagem de viabilidade**, aceitando apenas `.srt`, `.vtt`, `.ass` e `.ssa`, com limite de 50 MB, sem sobrescrever arquivos e sem duplicar idioma na mesma pasta.
* Detecção de idioma pelo nome do arquivo (`slsm/languages.py`), com fallback configurável (`--default-lang`, padrão `eng`).
* Interface web bilíngue PT/EN (abre em inglês), com pôsteres/títulos da Cinemeta quando disponível, bandeiras SVG com fallback textual offline e ordenação por Título/Data.
* Manifest de descoberta estático no GitHub Pages + portal `/configure` para instalar o servidor local no Stremio, com assinatura do catálogo stremio-addons.net.
* Distribuição como pacote Python `slsm` (comando `slsm-server`) na PyPI, sob licença MIT.

### Out of Scope:
* Staging e trânsito massivo de pedaços de binários em memória RAM, já que o staging passa a ser estritamente descritivo (requisição da estrutura da mídia e não da transferência da legenda).
* Autenticação via senhas robustas no endpoint de gerenciamento já que se supõe operação caseira segura (LAN controlada).
* Persistência dessa fila de staging do usuário, a RAM é recomeçada em shutdowns.
* Substituir ou corrigir o idioma de uma legenda já enviada: o arquivo é imutável pela aplicação (remova a pasta e envie de novo).
* Servidor WSGI de produção: o app usa o servidor de desenvolvimento do Flask, adequado ao uso local com poucos acessos.
* Cache ou paginação do grid de diretórios: a listagem é feita sob demanda para manter o código simples.

## 3. User Stories

| ID | As a … | I want to … | So that … |
|---|---|---|---|
| US‑01 | Stremio App | Pesquisar na chamada inicial do vídeo no Addon se existe legenda para essa mídia | O cliente em casa saiba imediatamente se deve baixá-la para exibir ou se indiretamente engilhou o processo de captura para o Admin intervir. |
| US‑02 | Usuário/Administrador | Visualizar uma lista consolidada das chamadas não atendidas que ficaram presas na Área de Staging | Descobrir de relance e revisar quais filmes/séries demandam legendas pela galera e cujos diretórios precisam nascer. |
| US‑03 | Usuário/Administrador | Autorizar a criação massiva de pastas pendentes em base aos itens mapeados | O sistema físico de arquivos seja devidamente estruturado dentro do padrão (`/movies/{ID}`) suportando depósitos posteriores. |
| US‑04 | Usuário/Administrador | Proceder voluntariamente ao Upload de arquivo(s) de legenda para uma dada mídia, identificando o idioma pela tag no nome do arquivo (ex.: `.eng`, `.pt-BR`, `.es-MX`) | O Stremio consiga distinguir, listar em Dropdowns paralelos e tocar diferentes traduções do mesmo vídeo local simultaneamente. |
| US‑05 | Usuário/Administrador | Purgar e esvaziar globalmente as captações não interessantes que lotaram a RAM/fila passivamente. (Clear Queue) | As detecções acidentais orgânicas não acumulem poeira, matando o lixo numa varredura única. |
| US‑06 | Usuário/Administrador | Alternar instântaneamente o idioma do Web App (Client-side i18n). | Operar nativamente a interface administrativa (Mega Grid, painéis, alertas) globalmente em múltiplos idiomas (PT/EN), guardando a escolha em cache. A interface abre em inglês por padrão. |
| US‑07 | Usuário/Administrador | Cancelar uma pendência específica do Staging | Descartar uma captação indesejada sem esvaziar toda a fila. |
| US‑08 | Usuário/Administrador | Ordenar o repositório por Título ou Data, crescente ou decrescente | Localizar rapidamente a mídia mais recente ou de um título específico. |

## 4. Requisitos Funcionais

### 4.1 Configuração Base
* **FR‑01:** Parâmetros de execução via CLI:
  * `--storage-path` (padrão `./subtitles_data`) define a raiz das mídias.
  * `--host` e `--port` (padrão `0.0.0.0:3001`) definem o bind HTTP.
  * `--default-lang` (padrão `eng`) define o idioma assumido quando o nome do arquivo não traz tag; valores inválidos são rejeitados.

### 4.2 Estrutura de Diretórios
* **FR‑02:**
  * Filmes: `{storage_path}/movies/{movie_id}/`
  * Séries: `{storage_path}/series/{series_id}/season_{season:02d}/episode_{episode:02d}/`
  * IDs recebidos do Stremio são validados (`tt\\d+`, com `:temporada:episódio` opcional) antes de qualquer acesso ao disco ou ao staging.
  * Todo caminho resolvido deve permanecer **estritamente dentro** de `{storage_path}`; a raiz e irmãos com o mesmo prefixo são rejeitados (`realpath` + `commonpath`).

### 4.3 Endpoints Integradores Stremio Add-on (Busca e Fila Automática)
* **FR‑03:** Servir o manifest local em `GET /manifest.json`:
  * `id`, versão, nome, descrição, logo, `resources: ["subtitles"]`, `types: ["movie", "series"]` e `stremioAddonsConfig` (issuer `https://stremio-addons.net` + assinatura).
  * `behaviorHints`: `configurable: true`, `configurationRequired: false`.
* **FR‑04:** Rotina de *Subtitle Pulling* do Stremio:
  * Valida o ID recebido; IDs inválidos devolvem `200` com array vazio, sem criar staging.
  * Procura `.srt`, `.vtt`, `.ass` e `.ssa` na pasta de referência.
  * **Se encontrado localmente:** devolve `HTTP 200` com a lista de legendas, cada uma com `id`, `lang` (detectado pelo nome) e `url` (nome do arquivo codificado). Quando há mais de uma legenda do mesmo idioma, inclui `label` para diferenciá-las.
  * **Se não encontrado:** devolve `200 OK` com `{"subtitles": []}` e registra a pendência no staging, desmembrando `extra` com `parse_qs` (`filename`, `videoHash`, `videoSize`). Se a mídia já estiver no staging, atualiza os metadados existentes.

### 4.4 Gerenciamento de Staging
* **FR‑05:** `GET /staged` – retorna uma cópia das pendências; itens com mais de 24 horas são descartados antes da resposta.
* **FR‑06:** `POST /authorize/<id>` e `POST /authorize/all`:
  * Executa `os.makedirs(target_dir, exist_ok=True)` apenas em caminhos confinados ao storage.
  * Processa item a item com captura de erro: falhas não interrompem os demais.
  * Remove do staging somente os itens autorizados com sucesso; os que falharam permanecem e são devolvidos em `failed`.
  * **Zero uploads ou salvos de arquivos na pasta ocorrem ao acionar esse botão.**
* **FR‑07:** `DELETE /staged/all` – limpa toda a fila em memória.
* **FR‑08:** `DELETE /staged/<id>` – remove uma pendência individual; retorna 404 se o ID não existir.
* O staging é protegido por lock (thread-safe) e não persiste entre execuções.

### 4.5 Submissão de Upload de Legenda Post-Processo
* **FR‑09:** `POST /upload`:
  * Recebe multipart form com `file` e `target_dir`.
  * Aceita apenas `.srt`, `.vtt`, `.ass` e `.ssa`, com limite de 50 MB por requisição.
  * O destino precisa ser uma pasta de mídia existente (`movies/...` ou `series/...`) confinada ao storage.
  * O nome passa por `secure_filename`; nome inválido é rejeitado.
  * **Gate de verificação:** bloqueia integralmente o upload se a árvore de diretórios da mídia ainda não existir.
  * **Não sobrescreve:** arquivo com o mesmo nome devolve `409 duplicate_file`; legenda já existente no mesmo idioma na pasta devolve `409 duplicate_language` com o idioma e o arquivo existente. A operação não é concluída em nenhum dos casos.

### 4.6 Web UI Administrativa e Localização (i18n)
* **FR‑10:** SPA local ativada na root (`/`) e em `/configure`:
  * **Card Board 1 (Demandas Pendentes):** fila consumindo requisições do Stremio, com pôster da mídia via Cinemeta, botões **Aprovar** e **Cancelar**, autorização em massa e exclusão global.
  * **Mega Grid Card (Repositório / File Input):** tabela com pôster/título da Cinemeta, mídia, **data**, legendas hospedadas (bandeira SVG + código do idioma) e upload/exclusão inline. As pastas raízes de séries são filtradas, priorizando as folhas de episódio.
  * **Ordenação:** somente as colunas **Título** e **Data**, crescente/descendente.
  * **Switcher I18n:** toggles PT/EN via dicionário JSON client-side, sem recarregar; abre em inglês e persiste a escolha (`sls_lang_v2` no LocalStorage).
  * **Fluxo de Instalação:** modal com as URLs `manifest.json` para `localhost` e para o IP da LAN, usando a porta real do servidor.
  * **Fallback de bandeiras:** se a imagem da bandeira falhar ou não houver internet, o código do país é exibido em texto.
  * Favicon (`/favicon.ico`) servido pela aplicação.
* **FR‑11:** Enriquecimento via Cinemeta é opcional: offline ou em erro, o grid exibe placeholders (`N/A`) e continua operando.

### 4.7 Detecção de Idioma das Legendas
* **FR‑12:** O idioma de cada legenda é inferido exclusivamente pelo nome do arquivo, centralizado em `slsm/languages.py`:
  * Códigos ISO 639-1/639-2, nomes em inglês/português, tags de região (`pt-BR`, `en-US`, `es-MX`, `zh-Hans`) e aliases de release (`truefrench`, `vostfr`, `latino`, `castellano`, `pob`).
  * A tag precisa ser um token no final do nome; códigos soltos no meio do título são ignorados de propósito (`It.2017...`, `Spartacus`, `Free.Guy`, `The.French.Connection`).
  * Arquivo sem tag reconhecível recebe o fallback configurável `--default-lang` (padrão `eng`).
  * O campo `language` não existe no staging: o Stremio não envia o idioma requisitado.

## 5. Requisitos Não Funcionais

| Categoria | Requisito |
|---|---|
| Memória | O staging contém apenas metadados curtos, anulando gargalos drásticos de armazenamento (Nenhum binário gigante subindo acidentalmente vai para memória buffer/RAM). Tolerando requisições na ordem de milhares tranquilamente. O Error 507 foi abortado nessa revisão. |
| Atomicidade | `authorize` processa item a item com captura de exceções: falhas de permissão não interrompem os demais itens. Os itens com falha permanecem no staging e são devolvidos ao administrador na interface. |
| Limpeza Expansiva (TTL) | As pendências sem ação são auto-drenadas após `24 horas` (expiração preguiçosa aplicada em toda leitura/mutação do staging), limitando tráfego defasado de testes antigos. |
| Confinamento de Caminhos | Toda operação de arquivo resolve o caminho e exige que esteja estritamente dentro de `storage_path`; a raiz e irmãos com o mesmo prefixo são rejeitados. |
| Concorrência | O staging é protegido por lock; requisições simultâneas não duplicam nem corrompem a fila. |
| Uploads | Somente formatos de legenda, no máximo 50 MB, sem sobrescrita de arquivo e sem duplicar idioma na mesma pasta. |


## 6. Arquitetura Técnica e Fluxo

### 6.1 Estrutura em Lógica Reativa RAM (Exemplo Realístico)
```python
staging_list = []  
{
    "id": "abc-e3b0-21a4",
    "type": "series",
    "media_id": "tt13875494",
    "season": 3,
    "episode": 11,
    "target_dir": "E://subtitles/series/tt13875494/season_03/episode_11/",
    "detected_at": 1690002131,
    "extra_info": {
        "filename": "Tracker 2024 S03E11 To the Bone 2160p AMZN WEB-DL DDP5 1 H 265-NTb.mkv",
        "videoHash": "fb86d6e64c2ccedf",
        "videoSize": "5010136924"
    }
}
```

### 6.2 O Circuito Orgânico do Stremio (Demonstrativo Passo-a-Passo)
1. Familia na Sala clica num filme no sofá (`ID: tt5500`) e o painel base do Stremio ativa as buscas de legendas do add-on.
2. O Add-On de vocês engatilha o sinal e o Stremio manda `GET /subtitles/movie/tt5500.json` ocultamente pro Servidor Local. O protocolo não informa o idioma desejado na requisição: o add-on devolve todas as faixas locais disponíveis, cada uma com seu `lang`.
3. Backend checa a pasta referencial. O arquivo físico *não existe* no drive.
4. Backend espertamente finaliza pro player Stremio com sucessos de JSON e array vazios `[]`. A família na sala verá que a legenda não rolou no menu de seleção e prosseguem o filme sem usar nosso add-on ou partem pra o OpenSubtitles público.
5. Em paralelo lá dentro da placa: A thread do nosso Backend anexou no dicionário de `staging_list` esse grito do ID `tt5500` dizendo *"Preciso que façam um diretório base pra mim"*.
6. SysAdmin (o Nerd de casa) acorda, entra no browser `http://localhost:3001`.
7. O SysAdmin checa que a família tentou assistir `tt5500`. Ele clica em **Aprovar** naquele item (ou em **Aprovar Todas**).
8. Python engole aquilo, aciona `os.makedirs(caminho)` gerando a pasta nula fisicamente e tira o item `tt5500` da memória. Se a criação falhar, o item permanece no staging e o erro é mostrado no painel.
9. SysAdmin vai tranquilamente em um site na nuvem, encontra a legenda SRT e faz download para Downloads do Windows.
10. SysAdmin volta ao nosso Server App Web na caixa de forms manual, escolhe "Upload for Filmes -> tt5500", e arrasta o SRT.
11. A Legenda é carimbada na respectiva pasta que já estava gerada te esperando.
12. Hoje novamente à noite a família da Play e o Stremio repete o passo 2. O Add-on responde em triunfo com os JSON de link de subtitle.

## 7. Integração e Validação do Stremio
Sem estresse pro View Component do player de video. Transparência completa, transformando a navegação comum com interações ativas em requests indiretos para criar estrutura na matriz Local.

O add-on foi **aprovado no catálogo stremio-addons.net**, com manifest de descoberta e portal `/configure` publicados no GitHub Pages.

## 8. Entregáveis Finalizados
* Pacote Python `slsm` publicado na PyPI, com o comando `slsm-server` (licença MIT).
* Backend Flask `slsm/server.py` e detecção de idioma `slsm/languages.py`.
* Dashboard web `slsm/templates/index.html`.
* Manifest de descoberta e portal de instalação `/configure` (GitHub Pages).
* Testes automatizados (`tests/`, `unittest`) e CI no GitHub Actions (Ubuntu/Windows; Python 3.9/3.12/3.14).
* Documentação: `README.md`, `README_PYPI.md`, `PUBLISHING.md` e `AGENTS.md`.

## 9. Critérios de Avaliação Sucesso Final
1. Requisições naturais sem salvamento pré-existente criam de fato enfileiramento lógico rastreável pelo Administrador.
2. A API impossibilita (com HTTP 400 Bad Request/Precondition Failed e aviso direto na interface web) que o Gerenciador Consiga upar arquivos cujas raízes de organização (Diretórios de Temporadas, episódios) NÃO ESTEJAM fisicamente dispostas e já ativas no FileSystem.
3. O administrador consegue converter essa pendência em pastas tangíveis sem bugs por meio da ação `Authorize`; falhas parciais não derrubam os demais itens.
4. Uma requisição é descartada automaticamente após `24h completas` sem ação do administrador.
5. Um upload de legenda duplicada no mesmo idioma é recusado com mensagem explícita, sem gravar o arquivo.
6. Nenhuma operação da aplicação grava ou apaga fora de `storage_path`.
7. O add-on está aprovado no catálogo stremio-addons.net e o pacote está disponível na PyPI.