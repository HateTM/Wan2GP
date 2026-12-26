# WanGP Cockpit — архитектура

> **Актуализация на 2026-12-26 — WF-004: переиспользуемые макро-узлы (subgraph / recipe).**
> Макро-узел `type: "subgraph"` хранит в `params.subgraph` самодостаточный подграф Studio IR и типизированный интерфейс
> `interface` (`inputs[].targets[]`, `outputs[].source`, `type`, `optional`, `variadic`, `config_kind`); в `params.overrides`
> лежат переопределения `"<innerId>.<param>"`. Узел хранится в IR как снимок (экспорт `.studio.json`, история запусков,
> Repeat и сайдкары не зависят от библиотеки блоков).
> - **Пакет `graph/subgraph/`**: `interface.py` (`normalize_interface` проверяет цели и порты интерфейса против внутреннего
>   графа, `build_macro_node` собирает интерфейс из граничных рёбер выделения с чистыми уникальными именами портов),
>   `expand.py` (`expand_graph` разворачивает макро рекурсивно в плоские v1-узлы `<macro>/<inner>` с детерминированными id
>   рёбер, переносом `enabled` и `overrides`, поддержкой fan-out по `targets`, пределом глубины 8; `scope_for_up_to`
>   считает scope для `up_to` макро-узла). Порты макро отдаёт `node_ports` через `ir/ports.py`; `subgraph` входит в
>   `ALL_KNOWN_NODE_TYPES`, но не в `V1_NODE_TYPES` (в палитру узлов сам по себе не добавляется).
> - **Развёртка на входе движка**: `validate_graph` и `execute_graph` валидируют/исполняют развёрнутый граф; `GraphRunner.start_run`
>   вычисляет `scope` уже на развёрнутом графе, но сохраняет в записи запуска исходный граф с макро. Хеши содержимого (`cache.py`)
>   не зависят от id узла, поэтому мемоизация шагов общая для отдельных узлов и тех же узлов внутри макро; `retry_run` переиспользует
>   внутренние `node_outputs`. `_BRACE_PLACEHOLDER` в `graph/nodes.py` допускает `/` в именах переменных (`{{m/a.text}}`).
>   Внешним наблюдателям раннер сообщает агрегированный статус макро-узла (`record["nodes"]` и SSE `node` содержат только
>   узлы верхнего уровня), а `cache_report` сворачивает `cached` по внутренним узлам. `POST /api/graph/subgraphs/collapse` и
>   `POST /api/graph/subgraphs/expand` — чистые преобразования графа без сохранения. ComfyUI-экспорт разворачивает макро.
> - **Рецепты**: `BlockStore.save` принимает опциональный `interface` и пишет `kind: "macro"`; старые плоские блоки работают
>   как прежде. `POST /api/graph/blocks` валидирует `interface` при наличии.
> - **Фронтенд**: чистая логика `subgraph.ts` (collapse/explode на канвасе с восстановлением внешних рёбер и fan-out портов);
>   store-методы `collapseSelectedToMacro` и `explodeMacro`; `syncNodePorts` и `irToReactFlow` берут порты макро из интерфейса.
>   Тулбар — кнопка **Collapse to macro**; контекстное меню и инспектор — **Expand macro (ungroup)**; отдельный модуль
>   `SubgraphInspector.tsx` (интерфейс, внутренние узлы, overrides, **Save as recipe**); макро-рецепты в сайдбаре вставляются одним узлом.
> - **Тесты**: `tests/test_graph_subgraph.py` (18), Vitest `subgraph.test.ts` (5), Playwright `e2e/test_spa_workflow_subgraph.py` (2).
>
> **Актуализация на 2026-12-26 — UX-001: стартовые шаблоны и мастер выбора.**
> `GET /api/graph/templates` отдаёт 12 шаблонов — 6 базовых (`basics`) и 6 пайплайнов (`pipelines`: Text → Image → Upscale,
> Image → Video → Spatial + Temporal Upscale, Video → Control / Edit, Image → Edit, Image → Remove Background, Text → Music), —
> привязанных к моделям и процессорам **этой** установки. Модуль `graph/templates.py` стал пакетом `graph/templates/`:
> `base.py` (строители узлов и рёбер), `starters.py`, `pipelines.py`, `adapt.py` (`Adapter`, `Role`).
> - **Роли моделей**: генеративный узел шаблона несёт `params._role` (`t2i`, `edit_image`, `bg_removal`, `i2v`, `video_control`,
>   `audio`). Адаптер подбирает модель по выходу (`main_output`), предпочитает установленные (`availability.available`) и
>   семейства роли (Flux / Z-Image / Qwen Image, Wan / LTX2 / MiniMax H3, VACE, ACE-Step, `fibo2_rmbg3`); у роли `t2i` есть
>   список `avoid` (edit / kontext / rmbg-модели не становятся text-to-image). Ничего не найдено — остаётся модель по умолчанию,
>   а шаблон получает `ready: false` и `missing`.
> - **Порты**: ребро, у которого выбранная модель не имеет входа, отбрасывается (`node_ports`), осиротевший входной узел
>   уходит, причина попадает в `notes`. Поэтому пайплайн Image → Video с одним text-to-video модулем превращается в рабочий
>   text-to-video, а не в нерабочий шаблон.
> - **Процессоры**: стадия `postprocess` берёт первый `enabled` процессор нужного типа и вида медиа с весами
>   `installed|not_required|unknown`; иначе — обычный для этой стадии (`lanczos`, `rife`) и `ready: false`, если каталог такие
>   процессоры знает, но ни один не готов.
> - Каждая запись: `id`, `name`, `description`, `category`, `category_label`, `graph`, `ready`, `missing`, `notes`, `models`
>   (id узла → `model_type`), `steps` (заголовки узлов по порядку).
> - **Фронтенд**: лениво загружаемый `WorkflowTemplatePicker.tsx` (отдельный чанк ~4 КБ) — вкладки All / Basics / Pipelines,
>   поиск по названию, описанию и шагам, карточка с цепочкой шагов, именами моделей и причиной `Not ready`. Открывается с пустого
>   холста (`WorkflowEmptyState`), кнопкой **Templates** в тулбаре и **Browse all templates…** в сайдбаре; при непустом холсте
>   предупреждает, что узлы будут заменены. Чистая логика — `workflowTemplates.ts`.
> - **Тесты**: `tests/test_graph_templates.py` (15), Vitest `workflowTemplates.test.ts` (6), Playwright
>   `e2e/test_spa_workflow_templates.py`.
>
> **Актуализация на 2026-12-26 — WF-006: мемоизация шагов, повтор с неудачного узла и запуск до узла.**
> Движок графов больше не исполняет неизменившиеся узлы заново, когда включён режим **Reuse cached outputs** (переключатель
> в тулбаре, по умолчанию выключен, запоминается в `localStorage`).
> - **Хеши содержимого** — новый модуль `graph/cache.py` поверх помощников ancestry `graph/scope.py`:
>   `H(узел) = digest(тип, enabled, нормализованные_параметры, хеши_вышестоящих)`. Нормализованные параметры — то, чем оперирует
>   исполнитель: настройки задачи WanGP для генеративного узла (`build_task_settings`), канонические процессор и параметры для
>   `postprocess` (`resolve_postprocess`: legacy `lanczos2` ≡ `lanczos` × 2), разрешённый файл входного узла, приведённые числа
>   ffmpeg-узлов. Заголовки, позиции и UI-ключи в хеш не входят; файлы идентифицируются путём, размером и mtime.
> - Хеши вышестоящих — `(порт-источник, порт-приёмник, H(источник))`, отсортированные по порту-приёмнику: порядок значений внутри
>   одного порта значим (`ffmpeg_concat`, вариадические `image_refs`). Плейсхолдер в параметрах (`{{style}}`, `$name`) добавляет
>   узел — производителя переменной, даже если ребра между узлами нет.
> - **Случайный seed**: узел с `seed < 0` (с нечисловым seed или, для генеративного узла, вовсе без seed) помечается `volatile` и сам по себе не переиспользуется; всё, что он
>   питает, тоже исполняется заново, потому что каждый выход хранит сигнатуру фактических входных значений и берётся из кэша
>   только при совпадении и хеша, и сигнатуры.
> - **Персистентность**: запись каждого запуска хранит `node_outputs` (хеш, сигнатура входов, значения портов, файлы с отпечатками,
>   объявленные переменные) в памяти и в `studio_runs.json`; схема записи вынесена из `runner.py` в новый `graph/run_record.py`.
>   Индекс кэша строится по всем запускам (новые вперёд) через `history_provider` раннера, поэтому выходы переживают перезапуск.
> - **Исполнитель** `graph/executor.py`: `reuse=OutputReuse(…)` берёт совпадающий выход вместо исполнения (состояние узла `reused`,
>   переменные объявляются заново, запись копируется в контрольную точку запуска); `scope=` ограничивает запуск (остальные узлы
>   получают состояние `excluded`, валидация и preflight охватывают только скоуп). Выходы ffmpeg именуются по хешу содержимого
>   (`<узел>_<hash>_trim.mp4`) и публикуются атомарно (`graph/media_ops.py`), поэтому запуски не перезаписывают файлы друг друга.
> - **Действия запуска**: `GraphRunner.start_run(…, reuse_cached=, up_to=)`, `retry_run(run_id, graph?, inputs?)` (продолжает
>   неудавшийся или отменённый запуск с сохранением выходов завершённых узлов, включая случайные; отредактированный узел просто
>   исполняется), `cache_report(graph)`; HTTP-ошибки запусков маппятся в одном месте (`graph_run_errors` в `runtime.py`).
> - **API**: `POST /api/graph/runs` принимает `reuse_cached` и `up_to`; добавлены `POST /api/graph/runs/{run_id}/retry` и
>   `POST /api/graph/cache/check`; снимки запуска отдают `node_outputs`, `node_hashes`, `reused`, `up_to`, `retry_of`, `failed_node`.
> - **Фронтенд**: переключатель **Reuse cached outputs** и кнопка **Retry from failed node** в тулбаре; **Run up to this node** в
>   контекстном меню узла (`WorkflowNodeMenu.tsx`) и в инспекторе; бейджи узлов `cached` / `reused` / `not run`. Логика запусков
>   вынесена из `WorkflowView.tsx` в хук `useWorkflowRuns.ts` поверх чистой логики `workflowCache.ts`.
> - **Тесты**: `tests/test_graph_cache.py` (18), `tests/test_graph_resume.py` (13), Vitest `workflowCache.test.ts` (7), Playwright
>   `e2e/test_spa_workflow_cache.py`.
>
> **Актуализация на 2026-12-26 — WF-005: динамический каталог процессоров WanGP.**
> Узел `postprocess` больше не перечисляет процессоры статически. Новый пакет `graph/processors/` читает живой каталог
> зарегистрированных процессоров самого WanGP (`postprocessing/catalog` — то же обнаружение, что использует Deepy для
> `wangp_postprocess`): `host.py` (ленивые мосты к реестрам; процесс считается «headless», пока в них не зарегистрирован ни один
> обработчик, поэтому тесты и E2E-харнесс не импортируют ядро), `catalog.py` (снимок с кешем на 10 c, статус
> `enabled|unknown|disabled`, статус весов `installed|missing|not_required|unknown`, объединение процессоров, общих для
> image/video/audio, и seam `set_catalog_provider` для инъекции), `params.py` (резолв параметров узла, включая legacy-значения
> `lanczos2`/`rife4` и top-level `prompt`/`replace_voice_sample`), `dispatch.py` (задача `WanGPSession`:
> `submit_media_postprocessing` / `submit_audio_remux` / `submit_audio_postprocessing`), `preprocessors.py` (контрольные
> препроцессоры guide-видео только со статусом весов: WanGP применяет их внутри генерации, отдельного запуска нет).
> Каталог отдаётся в `GET /api/graph/catalog` (`processors`) и `GET /api/graph/processors[?refresh=true]`; `validate_graph`
> остаётся чистой и принимает каталог инъекцией (`processor_catalog=`), без него узел проверяется только структурально.
> Канонические параметры узла: `{"process_type", "method": <id процесса>, "parameters": {"multiplier": 2, …}}` — масштаб
> теперь в `parameters.multiplier`, а объявленные процессором параметры уходят в слот `spatial|temporal_postprocessing_parameters`
> (раньше попадали в верхнеуровневые настройки задачи). Во фронте `PostprocessEditor.tsx` (стадия → процессор → параметры)
> построен на чистой логике `postprocessParams.ts`; общий fixture `tests/fixtures/processors/catalog_sample.json` используют
> pytest, Vitest и Playwright E2E.
>
> **Актуализация на 2026-12-26 — Cockpit 2.1.0: переименование и исправления.**
> До 2026-12-26 плагин назывался **WanGP Studio** и был доступен по адресу `/studio/`. Это имя и этот путь заняты
> плагином Omar92 из каталога upstream `plugins.json` (`gitlab.com/ooomar92/wangp-studio`), поэтому плагин переименован
> в **WanGP Cockpit** и регистрирует веб-приложение на **`/cockpit`** (`WEB_PATH` в `plugin.py`). Не менялись намеренно:
> папка плагина `plugins/wan2gp_studio` и пакет `wan2gp_studio`, класс `WanGPStudioPlugin`, переменные `STUDIO_*`,
> meta-тег `studio-api-base`, параметры `studio_sendto` и `studio_image_editor`, ключи `studio_pose_camera` и `poseCamera`,
> id IR `wan2gp-studio-graph`, формат экспорта `studio` и папка состояния `<workspaces>/studio/`.
>
> Исправления 2.1.0: набор генерационных узлов фронта (`GraphInspector.tsx`) приведён к `graph/ir.py` — `edit_video`
> вместо несуществующего `extend_video`; из `release_model` удалён осиротевший остаток проверки WanFlow; клиент отказывается
> от `.avif` до загрузки, как и сервер; состояние `no-upstream-ref` добавлено в легенду Plugin Health и docstring
> `plugin_health.py`; E2E-тест cutover выбирает бинарник esbuild текущей платформы. На исправления добавлены статические
> тесты в `test_spa_serving.py` (набор узлов, списки расширений, `release_model`).
>
> **Точка входа — вкладка WanGP UI.** Плагин объявляет вкладку `wan2gp_cockpit_app` (`add_tab`), которая встраивает SPA
> через same-origin iframe `./cockpit/?embedded=1` (так же, как Showrunner и Soulmancer), а `plugin_info.json` объявляет
> `app_url: /cockpit` и `fullscreen: true`. Из этих трёх значений ядро строит запись навигации приложения: Cockpit появляется
> среди приложений WanGP, у вкладки есть панель ядра с кнопкой Full Screen, а адрес `/cockpit/` открывает страницу запуска
> WanGP с этой вкладкой на весь экран — сам документ SPA отдаётся только по `/cockpit/?embedded=1`. Заголовки ответов
> разрешают ровно такое встраивание: `X-Frame-Options: SAMEORIGIN` и `Content-Security-Policy: frame-ancestors 'self'`.
> Ссылки, ведущие наружу (WanGP UI, SendTo, Worlds), открываются в новой вкладке браузера. Так как во встроенном фрейме
> `document.visibilityState` остаётся `visible` и при скрытой вкладке WanGP, страница слушает сообщение ядра
> `{wangpWebView: "hidden" | "shown"}` (`followHostVisibility` в `visiblePolling.ts`) и на `hidden` останавливает все опросы.
> Минимальная версия ядра поднята с 18.84 до 19.0: навигация приложений появилась в WanGP v19.
>
> **Актуализация на 2026-12-25 — 2.0.0 (React SPA):**
> Ниже основная часть документа (§1–§10) сохранена как описание ванильной версии 1.8 (теперь legacy). После этапов 1–7 плана
> перехода на SPA (файл плана в репозиторий не входит) действует новая конфигурация:
>
> - **Версия:** `2.0.0` (синхронно в `plugin_info.json`, `plugin.py`, топбаре SPA и `SettingsView`).
> - **Точки входа:** `/cockpit/` отдаёт собранный React 19 + TypeScript SPA (`web/spa/index.html` с инъекцией
>   `<meta name="studio-api-base" content="<root_path>/api/">`, статика на `/cockpit/assets/<hash>` — только из `web/spa/assets`).
> - **Удаление legacy выполнено:** после успешной реальной GPU-приёмки (`scripts/gpu_acceptance.py` -> PASS на RTX 5070 Ti,
>   дрейф VRAM <= 0.02 GiB) и подтверждения владельцем работы по LAN с физического второго устройства удалены
>   `web/index.html`, `web/assets/*`, `workflow_compat.py`, страницы `legacy*` и маршруты `/api/workflow/*`, а также
>   зависимость от `wan2gp-wanflow-ui`. Откат к классической версии — git-тег `studio-v1.8-legacy`.
> - **Стек фронтенда:** React 19, TypeScript (strict), Vite (код в `frontend/`, сборка в `web/spa/`, бандлы коммитятся),
>   TanStack Query 5 (дефолт `gcTime: 60s`, `refetchOnWindowFocus: false`, `refetchIntervalInBackground: false`),
>   Zustand 5 (`graphStore`, `generateUiStore`, `jobsStore`). Пять тяжёлых экранов (`WorkflowView`, `DashboardView`,
>   `ModelsView`, `ResourcesView`, `PluginsView`, `SettingsView`) и `PoseCameraModal` (three.js/R3F) подключены через
>   `React.lazy`, поэтому холодный старт Generate не загружает ни React Flow, ни three.js.
> - **Разделы SPA:** Generate (параметрическая триада на `native_settings`, медиа-слоты, 3D Pose & Camera, SSE `/api/jobs`),
>   Workflow (React Flow поверх собственного ядра `graph/` без `wan2gp-wanflow-ui`, инспектор на `ParameterForm` с бейджами
>   `From node`, импорт/экспорт в форматах `studio` и ComfyUI JSON, библиотека и блоки, SSE статусов узлов), Queue и Media Center
>   (виртуальный скроллер, оконный кеш максимум 3 страниц по `PAGE = 200`, Upload Center с 2 параллельными XHR), Models,
>   Dashboard, Resource Center + SystemPopover (один общий таймер телеметрии 2 с при открытом экране или попапе, SVG-спарклайны
>   на 60 точек), Plugin Health (ручной refresh, ограниченный опрос до 30 с, без автообновления кода) и Settings
>   (реестр `/api/environment`, версии, базовый URL API, тексты лицензий из нового маршрута `GET /api/licenses`).
> - **Собственный графовый движок `graph/`:** `ir.py` (IR `wan2gp-studio-graph` v1, валидация портов/циклов, топологическая
>   сортировка, нормализация legacy), `store.py` (атомарные JSON-хранилища графов и блоков с защитой от path traversal и slug
>   regex), `comfy.py` (импорт/экспорт с отчётом `unsupported_nodes`), `native_settings.py` (параметры из `model_def` без форка),
>   `nodes.py` (`build_task_settings` исключает сервисные ключи вроде `poseCamera`), `executor.py` (исполнение на `Session.submit_task`,
>   preflight путей только для input-узлов), `runner.py` (`MAX_ACTIVE_RUNS = 3`, `RLock`, сериализованный релиз VRAM только
>   при отсутствии активных соседних запусков, буфер 400 событий, `partial=True` при отмене, сайдкары `<file>.studio.json` только
>   внутри `graph_outputs`). Все маршруты `/api/graph/*` работают при отсутствии/выключении `wan2gp-wanflow-ui`; графы Cockpit
>   попадают в общий реестр `/api/tasks` с `engine: "studio-native"`, Repeat из Queue ветвится в `/api/graph/runs/{id}/repeat`.
> - **3D Pose & Camera:** цели портов аудируются на бэкенде (`pose_targets.py`: `image_start`, `image_refs`, а `image_guide`
>   только для сырого режима `"V"` без переэкстракции). Модалка монтирует `<Canvas frameloop="demand">` только на время открытия,
>   при закрытии освобождает геометрии/материалы/текстуры/render targets и вызывает `forceContextLoss()`. Экспорт идёт через
>   `WebGLRenderTarget` (`samples: 4`) в один переиспользуемый буфер пикселей. В Generate результат пишется в `settings` +
>   `studio_pose_camera`, в Workflow — в `params` узла + `params.poseCamera`.
> - **SSE:** и `/api/jobs/{id}/events`, и `/api/graph/runs/{id}/events` поддерживают возобновление после обрыва как по
>   заголовку `Last-Event-ID`, так и по `?cursor=`, отдавая только события строго после курсора и одиночный `event: end`.
>   Клиент `src/api/sse.ts` передаёт последний `id` в `?cursor=` при ручных переподключениях и закрывает сокет навсегда на `end`.
>
> **Важно:** основной текст ниже (§1–§10) сохранён как архивное описание ванильной версии 1.8 и написан до переименования:
> он называет плагин WanGP Studio (коротко «Studio») и указывает адрес `/studio/`. Упомянутые в нём `web/index.html`,
> `web/assets/*`, `workflow_compat.py`, `/studio/legacy/` и `/api/workflow/*` удалены из кода и приведены здесь только для
> исторического контекста. Разделы §11–§15 описывают текущее состояние 2.1.0. Актуальная инфраструктура — SPA, `/api/graph/*`
> и нативный `graph/`.

**Дата фиксации:** 2026-12-26 (версия 2.1.0: переименование в WanGP Cockpit, адрес `/cockpit/` и исправления; блок 2.0.0 добавлен 2026-12-25; архивная часть — 2026-12-24).
**Состояние кода:** ветка `main`, ядро WanGP **v24.01** после выравнивания с upstream 2026-12-25; плагин 2.1.0.
**Объект описания:** плагин `plugins/wan2gp_studio` (`plugin_info.json`, тип `app`): бэкенд `plugin.py` и `graph/`, SPA в `frontend/`, а также его точки сопряжения с ядром WanGP.

Метод подготовки: чтение исходников плагина, `shared/api.py`, `shared/utils/plugins.py`, `shared/utils/plugin_navigation.py`, `wgp.py`; сборка SPA, Vitest, typecheck и прогон тестовых наборов.

### Связь с остальной документацией Cockpit

| Документ | Роль | Актуальность на дату документа |
|---|---|---|
| **Настоящий файл** | Блоки 2.0 и 2.1 вверху и §11–§15 — текущая архитектура; §1–§10 — архив ванильной 1.8 | Нормативное по коду `main` |
| `README.md` (в корне плагина) | Краткое описание, установка, разделы, полный список маршрутов, расположение состояния | Текущее |
| `USER_GUIDE.md` | Пользовательские сценарии | Для пользователей |
| `INTEGRATION.md` | Уровни интеграции L1/L2/L3 с внешними плагинами, протокол SendTo, правила деградации | Текущее |
| `TROUBLESHOOTING.md` | Ошибки 404/401/503/422, NVML, пустая галерея, известные проблемы | Текущее |
| `PROMPT_ENGINEER.md` | Замысел отложенного узла Prompt Engineer | Не реализован в 2.1.0 |
| `STUDIO_PARAMETER_SCHEMA.md` | Аудит источников полей параметров для визуального инспектора (ST17-01) | Проверено автором на коммите `da29209c` (ядро 18.84); источники данных те же, но набор полей моделей v22.02 требует повторной выборочной сверки |
| `STUDIO_17_UI_REPORT.md` | Отчёт по инкрементам ST17 (токены, оболочка, инспектор, слоты медиа) | Описывает поэтапную поставку ванильной 1.7; исторический |

---

## 1. Назначение и базовые инварианты

WanGP Studio — полноэкранный веб-интерфейс поверх уже запущенного runtime WanGP. Он обслуживается тем же ASGI-сервером FastAPI/Starlette, что и основной Gradio-интерфейс, по пути **`/studio/`**, и работает в той же Python-сессии (in-process).

Главные инварианты, выдержанные во всём коде:

1. **Один runtime и одна очередь.** Studio не вызывает `shared.api.init()` и не поднимает второй процесс или второй экземпляр генерационного цикла. Прямая генерация идёт через `WanGPSession`, привязанную к очереди WebUI (`webui_state=...`, `webui_append=True`). Узлы графов исполняются раннером WanFlow, который сабмитит задачи в ту же нативную очередь.
2. **Второго фронтенд-сервера и сборщика нет.** Интерфейс — статические HTML, CSS и JavaScript без фреймворков, бандлеров, npm-зависимостей и графовых библиотек. Модули подключаются тегами `<script defer>` в фиксированном порядке.
3. **Настройки модели — единственный источник значений.** Каталог моделей, дефолты, схемы диапазонов, пресеты и LoRA читаются из API ядра и `model_def` на момент запроса. Схема параметров Studio добавляет слой представления (группировка, подписи, виджеты), сохраняя все ключи объекта `settings` неизменными, включая ключи, о которых интерфейс ничего не знает.
4. **Ограничение ресурсов.** В бэкенде не хранятся PIL-картинки и MP4-кадры превью в памяти. Индекс медиа держит только файловые факты. Буферы SSE ограничены по числу событий, количество параллельных запусков и размер очереди ограничены константами.
5. **Деградация вместо падения.** Отсутствие или выключение опционального плагина (прежде всего `wan2gp-wanflow-ui`), недоступность NVML, потеря файла после публикации — переводят соответствующую секцию в явное состояние с объяснением и путём обхода, без падения остального приложения.

---

## 2. Версионный статус и состав кода

В пакете сосуществуют три слоя развития, которые легко спутать при чтении:

- **База V4.5 / v1.6.1**: единый реестр задач (`/api/tasks`), персистентность истории, V4.5-разделы (Generate, Models, Queue и др.), VRAM-менеджмент workflow-запусков. В `plugin_info.json` и строке запуска `plugin.py` версия плагина равна **`1.6.1`**.
- **Слой 1.7 (ST17-*)**: визуальный инспектор параметров из схемы, единая система `WanGPStudioControls` / `WanGPStudioParameters` / `WanGPStudioParameterState`, слоты медиа `WanGPStudioMedia`, переработка оболочки в горизонтальную верхнюю панель, область превью, нижний док медиа, попапы ресурсов и помощи. В `index.html` у большинства модулей и стилей стоит query-версия `?v=1.7.0`.
- **Слой 1.8 (точечно)**: тест `e2e/test_v18_media_picker.py` расширяет проверки пикера медиа. Отдельного изменения `plugin_info.json` под 1.8 в коде нет.

### 2.1 Python-бэкенд

| Файл | Строк | Назначение |
|---|---:|---|
| `plugin.py` | 1610 | Класс `WanGPStudioPlugin(WAN2GPPlugin)`, фабрика FastAPI-приложения `create_web_app`, все HTTP- и SSE-маршруты, `_JobRecord` и `_StudioCallbacks`, история задач, Gradio-мост SendTo и `SENDTO_BRIDGE_JS` |
| `workflow_compat.py` | 1113 | Фасад `WorkflowCompat` над опциональным `wan2gp-wanflow-ui`: загрузка модулей, каталог, CRUD графов и блоков, шаблоны, импорт/экспорт ComfyUI, валидация, потоки исполнения, отмена и релиз моделей из VRAM |
| `media_index.py` | 648 | Инкрементальный индекс медиа `MediaIndex`, стабильный `media_id_for`, факты файлов и чтение встроенных метаданных (в т.ч. `.wgpworld`) |
| `sendto.py` | 415 | Реестр `SendToRegistry` (одноразовые hand-off id с TTL 120 с), парсинг и валидация манифестов `sendto.json` целевых плагинов, `inbox_append` в Gradio `state` |
| `plugin_health.py` | 339 | `PluginHealthService`: сравнение установленного плагина с upstream через локальные git-метаданные (и фоновый `fetch` по запросу), состояния форков, совместимость с версией WanGP |
| `telemetry.py` | 166 | `Telemetry`: read-only снимок CPU/RAM через `psutil` и GPU через `pynvml` с ленивой инициализацией и кешированием на 1.5 с |

### 2.2 Фронтенд (`web/`)

`web/index.html` (522 строки) подключает два CSS-файла (`studio.css`, `controls.css`) и 16 JS-файлов в порядке, заданном порядком определения общих неймспейсов:

| Модуль | Неймспейс (`window.*`) | Роль |
|---|---|---|
| `studio.js` | `WanGPStudio`, `WanGPStudioImageEditor` (потребитель `WanGPStudioCanvas`) | Ядро оболочки: `api` (fetch с разбором ошибок), `toast`, `esc`, каталог моделей, инспектор Workflow-вью, `setView`/`VIEW_CONFIG`, очередь и её бейдж, health-проба |
| `gallery.js` | `WanGPStudioGallery` | Media Center: оконное кеширование страниц, лайтбокс, очередь загрузок, SendTo, передача медиа в канвас |
| `workflow.js` | `WanGPStudioCanvas` (`workflow.js:679`) | Управление sandboxed iframe канваса: сборка `srcdoc`, мост `postMessage`, каталог workflow, запуски, SSE и отмена |
| `telemetry.js` | `WanGPStudioTelemetry` | Экран Resource Center, опрос `/api/telemetry` раз в 2 с при активном экране |
| `plugins.js` | `WanGPStudioPlugins` | Экран Plugins: панель здоровья плагинов и ручной refresh с fetch |
| `dashboard.js` | `WanGPStudioDashboard` | Экран Dashboard: сводка моделей и активности, опрос раз в 5 с при активности |
| `settings.js` | `WanGPStudioSettings` | Экран Settings: таблица интеграций и возможностей плагинов из `/api/environment` |
| `media-picker.js` | `WanGPStudioMedia` | Единые правила ролей медиа и проверки типов файлов (MIME → расширение, случай `.gif`), для Generate и Workflow |
| `parameter-schema.js` | `WanGPStudioParameters` | Адаптер метаданных WanGP → список дескрипторов полей для инспектора |
| `parameter-state.js` | `WanGPStudioParameterState` | Бухгалтерия поверх объекта `settings`: статусы полей, сбросы, `custom_settings`, сохранение неизвестных ключей |
| `controls.js` | `WanGPStudioControls` | Чистые строковые генераторы разметки контролов + единственная DOM-функция `mount()` с локальным обновлением полей |
| `generate.js` | `WanGPStudioGenerate` | Экран быстрой генерации без графа: карточка модели, промпты, инспектор параметров, JSON, слоты, Run |
| `models.js` | `WanGPStudioModels` | Экран Models (MANAGE): read-only каталог, пресеты и LoRA-инвентарь, действия перехода в Generate/Workflow |
| `popovers.js` | `WanGPStudioPopovers` | Всплывающие панели ресурсов (по GPU-чипу) и помощи: открытие без перестроения сетки, Escape/клик вне панели |
| `dock.js` | `WanGPStudioDock` | Складная нижняя лента последних 24 медиа-файлов (грузится при разворачивании, без опроса) |
| `preview.js` | `WanGPStudioPreview` | Большая область предпросмотра результатов на экране Generate: фильтр по типу, воспроизведение, лента из 24 элементов |

Также в `web/assets/` лежат `canvas.html`, `canvas.css`, `canvas.js` — вендоренная копия канваса WanFlow (обновляемая локально под Studio). Внутри iframe она работает автономно и публикует наружу сообщения через `window.parent.postMessage`. Канвас также использует `WanGPStudioParameters` и `WanGPStudioControls` — те же модули, что и Generate, поэтому параметр модели получает одинаковый контрол в обоих экранах.

---

## 3. Монтирование в WanGP и модель доступа

### 3.1 Жизненный цикл плагина

`WanGPStudioPlugin.setup_ui()` (`plugin.py:339`) делает следующее:

1. Запрашивает у хоста глобальные функции и объекты через `request_global`:
   - `server_config`, `app`;
   - `list_model_defs`, `get_model_def`, `get_base_model_type`, `get_parent_model_type`, `get_model_family`, `get_default_settings`, `get_lora_dir`, `get_resolution_choices`.
2. Регистрирует веб-приложение: `self.register_web_app("/studio", self.create_web_app)` (`shared/utils/plugins.py:591`). Фабрика вызывается один раз при старте сервера.
3. Для моста SendTo запрашивает Gradio-компонент `state` (`request_component("state")`), добавляет глобальный JS `add_custom_js(SENDTO_BRIDGE_JS)` и вставляет скрытый блок управления после компонента `gen_status` (`insert_after("gen_status", self._build_sendto_bridge)`). Ошибка регистрации якоря перехватывается и выводится в консоль, чтобы она не ломала старт WanGP.

Физическое монтирование выполняет `mount_web_apps(app, base_url)` из `shared/utils/plugin_navigation.py:97` (вызывается на этапе подъёма общего веб-сервера из `shared/deepy/hybrid.py`):

```python
app.mount(web_app.path, web_app.factory())  # /studio → внутреннее FastAPI-приложение
```

Поскольку подприложение смонтировано на корневом `app` WanGP, к его HTTP- и SSE-эндпоинтам применяется существующая аутентификация и сетевая политика сервера WanGP. Адрес при старте печатается в консоль (`WanGP Studio App: http://<host>:<port>/studio/`). Пользователь открывает `http://<host>:<port>/studio/`.

### 3.2 Заголовки безопасности и статика

`create_web_app()` создаёт FastAPI с отключёнными `docs_url`, `redoc_url` и `openapi_url`.

Middleware `studio_security_headers` выставляет на каждый ответ:

- `X-Frame-Options: DENY`;
- `Content-Security-Policy: frame-ancestors 'none'`, если CSP ещё не задан выше по стеку;
- для путей `/api/*` — `Cache-Control: no-store` (причина зафиксирована в коде: эвристическое кеширование GET-ответов браузером ранее приводило к возврату устаревших снимков задач при опросе).

Маршрут `GET /studio/` возвращает `FileResponse(web/index.html)`. Каталог `web/assets` смонтирован как `StaticFiles` по `GET /studio/assets/...`. Внутренние URL фронтенда используют относительные пути (`assets/...`, `api/...`), поэтому приложение работает при префиксе `root_path` (например, за обратным прокси).

### 3.3 Общая схема взаимодействия

```mermaid
flowchart LR
  subgraph Browser["Браузер (/studio/)"]
    Shell["Оболочка studio.js + VIEW_CONFIG"]
    Gen["Generate (generate.js)"]
    Gal["Media Center (gallery.js)"]
    WF["Workflow host (workflow.js)"]
    Canvas["Sandboxed srcdoc iframe (canvas.js)"]
    WF -- "postMessage WAN2GP_WORKFLOWS_V2" --> Canvas
  end

  subgraph FastAPI["FastAPI-подприложение Studio (plugin.py)"]
    Routes["HTTP + SSE маршруты"]
    Jobs[("_JobRecord + _StudioCallbacks<br/>память + studio_jobs.json")]
    WFAdapter["WorkflowCompat<br/>адаптер WanFlow"]
    MI["MediaIndex"]
    Tel["Telemetry"]
    PH["PluginHealthService"]
    ST["SendToRegistry"]
  end

  subgraph WanGP["Процесс WanGP"]
    DS["Deepy / Plugin service<br/>deepy.web_session()"]
    Session["WanGPSession<br/>(webui_state, webui_append=True)"]
    Queue["Нативная очередь WanGP<br/>wgp.py / _process_inline_queue"]
    WFRunner["wan2gp-wanflow-ui:<br/>graph_runner.run_graph"]
    Gradio["Gradio UI + session state<br/>(скрытый мост SendTo)"]
  end

  Shell & Gen -->|"POST /api/jobs, GET /api/tasks"| Routes
  Shell & Gen -->|"GET /api/jobs/{id}/events (SSE)"| Routes
  Gal -->|"медиа / upload / sendto"| Routes
  WF -->|"CRUD, validate, runs, SSE"| Routes
  Routes --> Jobs --> Session
  DS --> Session
  Session --> Queue
  Routes --> WFAdapter --> WFRunner --> Queue
  Routes --> MI & Tel & PH & ST
  ST -. "park handoff id" .-> Gradio
  Gradio -. "inbox_append(state, inbox_key)" .-> Gradio
```

---

## 4. Сессия WanGP и прямые задания генерации

### 4.1 Одна ленивая сессия на процесс

Метод `_get_session()` (`plugin.py:363`) хранит единственный экземпляр сессии под `_session_lock`:

```python
self._session = self.deepy.web_session()
```

`deepy.web_session()` (`shared/deepy/plugin_jobs.py:1109`) возвращает `shared.api.WanGPSession` с параметрами:

- `webui_state = service._state` — внутренний словарь состояния уже работающего Gradio WebUI, поэтому `_use_webui_queue = True`;
- `webui_append = True` — задачи встают в общую очередь по порядку (режим добавления кнопкой *Add to Queue*), а не как одна приоритетная задача;
- `session._gradio_webui_context = {"load_queue": service.load_inline_queue}` — пробуждение встроенной очереди из любого потока без ожидания активного Gradio-события;
- `console_output=False`, `console_isatty=False` — генерация не перехватывает поток консоли Studio.

Если runtime ещё не готов, `session_or_503()` переводит исключение в `HTTPException(503, "WanGP web session is not ready...")`.

### 4.2 Модель записи `_JobRecord`

Каждое Studio-задание генерации получает собственный UUID (`hex`) и запись `_JobRecord` (`plugin.py:206`):

| Поле | Содержание |
|---|---|
| `id`, `model_type`, `prompt` | UUID, тип модели, префикс промпта до 240 символов |
| `settings` | Глубокая копия исходного объекта настроек (для Repeat) |
| `status` | `submitting` → `queued` → `running` → `completed` / `failed` / `cancelled` |
| `progress`, `phase`, `message` | Текущий процент, фаза (например, этап денойза) и текстовый статус |
| `generated_files`, `errors` | Списки путей результатов и сообщений ошибок (дедуплицированы при завершении) |
| `session_job` | Ссылка на `SessionJob` на время исполнения |
| `_events` | `collections.deque(maxlen=100)` с монотонным `id` от 1 |
| `_lock` | Отдельный `threading.Lock` записи |

Замечание по терминологии: «Studio-задание» — это учётная запись самой Studio внутри её фасада. В очереди ядра задачи появляются после вызова `session.submit_task(...)`. Поэтому `GET /api/jobs` показывает задания, отправленные через Studio (плюс до 50 восстановленных с диска терминальных), а не всю нативную очередь WanGP.

### 4.3 Поток сабмита (`_start_job`, `plugin.py:1424`)

1. Проверяет `settings.model_type` (иначе HTTP 400) и существование `model_def` через `session.get_model_def` в threadpool (иначе HTTP 400).
2. Создаёт `_JobRecord` и под `jobs_lock` обслуживает лимиты:
   - вытесняет самые старые завершённые записи, чтобы в памяти держалось максимум 50;
   - если активных (не терминальных) заданий уже `>= 50`, возвращает **HTTP 429**.
3. Выполняет `session.submit_task(settings, callbacks=_StudioCallbacks(record))` через `starlette.concurrency.run_in_threadpool` — сабмит блокирующий и не должен стопорить event loop.
   - При синхронном исключении внутри `submit_task` запись сразу переходит в `failed`, генерируется событие `error`, вызывается `_persist_finished_jobs()` (иначе упавший синхронно джоб пропадал бы после перезапуска) и исключение уходит клиенту.
4. Запоминает возвращённый `SessionJob` в `record.session_job` и запускает daemon-поток `WanGP-Studio-<id8>` с функцией `collect_result`.
5. `collect_result` блокируется в `job.result()` до завершения, записывает `generated_files` и `errors` из `GenerationResult`, выставляет итоговый `status` (`completed` при `result.success`, иначе `cancelled` при `result.cancelled`, иначе `failed`) и эмитит `complete`.
6. В `finally` потока обнуляет `record.session_job` (комментарий в коде: `SessionJob` может удерживать в `GenerationResult` крупные тензоры, которые после сведения результата к метаданным больше не нужны в памяти), эмитит `closed` и сохраняет историю на диск.

Клиент сразу после `POST /api/jobs` получает `{"job_id": ..., "status": "queued"}`.

### 4.4 Колбэки `_StudioCallbacks`

Адаптер переводит колбэки `SessionJob` в события записи:

- `on_status(status)` → событие `status` и поле `message`.
- `on_progress(update)` → поля `progress` (0..100), `phase`, `message`, `status="running"`, событие `progress` с `current_step`, `total_steps`, `task_index`, `task_count`.
- `on_preview(preview)` → событие `preview` **только с метаданными**: `phase`, `progress`, булевы `has_image` и `has_video`. Сами объекты `PIL.Image` и байты видео из колбэка не сохраняются нигде — ни на диске, ни в `deque`, ни в SSE.
- `on_error(error)` → добавление строки в `errors` и событие `error`.

### 4.5 Отмена и SSE

**Отмена** (`POST /api/jobs/{job_id}/cancel`) вызывает `session_job.cancel()`:

- неизвестный `job_id` → 404;
- `session_job` ещё не привязан (задача в состоянии `submitting`) → 409 *Job has not been admitted by WanGP yet*;
- успешный вызов → событие `cancel_requested` в поток и ответ `{"status": "cancellation_requested"}`. Финальный переход статуса делает `collect_result`, когда `job.result()` завершится с признаком `cancelled`.

**SSE** (`GET /api/jobs/{job_id}/events`) — асинхронный генератор `StreamingResponse(media_type="text/event-stream")`:

- стартовый курсор берётся из query `?cursor=` или заголовка `Last-Event-ID` (при `ValueError` — 0);
- на каждой итерации читает `record.events_after(position)` и отдаёт кадры `id: <id>\ndata: <json>\n\n`;
- когда статус записи терминальный и все события отданы (`position >= latest`), отдаёт кадр `event: end\ndata: {}` и выходит из цикла;
- между кадрами спит `asyncio.sleep(0.35)` (сотня миллисекундной блокировки нет — это корутина), раз в 15 с шлёт комментарий `: keep-alive`;
- заголовки ответа: `Cache-Control: no-cache`, `X-Accel-Buffering: no` (для прокси Nginx).

На стороне клиента генерационные задания сопровождаются опросом `/api/tasks` (см. §9.5), а постоянное `EventSource` в JS открывается для workflow-запусков (`workflow.js:436`). В протоколе `GET /api/jobs/{id}/events` сервер полностью готов к EventSource (включая восстановление с `Last-Event-ID`).

### 4.6 Персистентность истории и почему подкаталог `studio/`

Файлы истории лежат в `<workspaces_dir>/studio/`:

- `studio_jobs.json` — терминальные задания генерации (`studio_jobs.json` хранит до 50 записей по `created_at` и включает полное `settings` для Repeat);
- `studio_runs.json` — терминальные запуски графов (также до 50, компактная форма записи от `compact_run`).

Механика записи (`_persist_finished_jobs`, `_persist_finished_run`): отдельный lock на тип истории, чтение текущего файла с диска, слияние по `id`, сортировка, запись во временный `<name>.tmp` и атомарный `os.replace` на целевой путь.

При старте приложения вызывается `_migrate_legacy_history(...)`: файлы, оставшиеся в корне `workspaces/` от версий 1.5.0/1.6.0, переносятся через `os.replace` в `workspaces/studio/`. Причина описана прямо в коде: `WorkspaceStore` ядра считает каждый `workspaces/*.json` манифестом воркспейса и отказывался подниматься в Safe Mode, наткнувшись на файл истории Studio. Скрипт миграции старого расположения уже выполнен у работающих пользователей, но логика оставлена в коде намеренно.

---

## 5. Единый реестр задач `/api/tasks`

Чтобы экран Queue показывал единую историю вместо двух разрозненных списков, `GET /api/tasks` собирает записи двух видов в общий формат (`plugin.py:1317`):

- `kind: "generation"` — из памяти `jobs` + терминальные записи с диска `studio_jobs.json` (память имеет приоритет по `id`); поля `name = model_type`, `message`, `phase`, `outputs = generated_files`.
- `kind: "workflow"` — из `workflow.all_runs()` + записи с диска `studio_runs.json` (без дублей по `id`); поля `name = run.name`, `phase = run.phase или _running_node_title(run)` (название узла, чей статус сейчас `running`, вычисляется по снимку `graph`), `outputs = run.outputs`, флаг `has_graph` и полный `graph` (если не передан `?summary=true`).

Правила выдачи:

- сортировка: сначала активные задачи, затем по `created_at` по убыванию;
- возвращаются не более 50 записей;
- для каждого пути в `outputs` добавляется `media: [{"id": media_id_for(path), "name": basename(path)}]`, чтобы карточка результата сразу умела построить ссылку на миниатюру Media Index без дополнительного поиска.

Сопутствующие маршруты:

- `GET /api/tasks/{task_id}/graph` — возвращает снимок `graph` запуска workflow (в памяти или на диске); если снимка нет — 404;
- `POST /api/tasks/{task_id}/repeat` — повторяет **workflow-запуск** с сохранённым `graph` и `inputs`, если запуск терминальный (иначе 409). Для обычных заданий генерации Repeat выполняется через `POST /api/jobs/{job_id}/repeat`.

---

## 6. Подсистема графов (Workflow)

### 6.1 Уровни зависимости и ленивая загрузка

Графовый движок принадлежит отдельному плагину `wan2gp-wanflow-ui` (уровень интеграции **L2**, лицензия Apache-2.0). Это живой локальный форк с собственным `.git` и remote `Javier-bat/wan2gp-wanflow-ui`, одновременно трекаемый в основном репозитории как вендоренный снимок. Дрейф между двумя копиями контролирует `tests/test_vendored_sync.py` (см. §14).

`WorkflowCompat` в `workflow_compat.py` инкапсулирует всю работу с этим плагином. `workflow.state()` вычисляется динамически:

| Состояние | Условие |
|---|---|
| `not_installed` | В папке плагинов нет `wan2gp-wanflow-ui/plugin.py` |
| `disabled` | Плагин есть на диске, но `enabled_provider` (`self._wanflow_enabled` → `app.plugin_manager.get_all_plugins()`) не видит его среди загруженных менеджером |
| `incompatible` | `plugin_info.json` версии ниже `min_version` (Studio передаёт `min_version="0.1.0"`) |
| `available` | Все три проверки пройдены |

Модули движка загружаются один раз и кешируются (`_load_modules`, под `RLock`): через `sys.path` добавляется папка `plugins/`, затем `importlib.import_module("wan2gp-wanflow-ui.<name>")` — Python-имена модулей содержат дефис в имени пакета, поэтому загрузка идёт по строковому пути `importlib`, а не обычным `import`. Загружаются пять модулей: `graph_model`, `graph_store`, `block_store`, `node_registry`, `graph_runner`. Исключение каждого модуля сохраняется как значение в словаре `modules`, и `_module(name)` превращает его в `WorkflowUnavailable` только при обращении к конкретному модулю. Обязательным является `graph_model`: его ошибка сразу приводит к `WorkflowUnavailable`.

`workflow_gate()` в `plugin.py` вызывается перед каждым маршрутом `/api/workflow/*` (кроме `/status`). При состоянии, отличном от `available`, он возвращает **HTTP 503** со структурированным `detail`:

```json
{
  "state": "not_installed",
  "plugin": "wan2gp-wanflow-ui",
  "message": "WanFlow UI is not installed. Install it from the WanGP Plugin Manager, then restart.",
  "fallback": {"href": "/", "label": "Open WanFlow UI (native tab)"}
}
```

Состояние `GET /api/workflow/status` при этом всегда отвечает `200` и возвращает `workflow.info()` — фронтенд по нему решает, рисовать канвас или карточку недоступности.

### 6.2 Каталог `native_settings` — скрытая зависимость от форка

Для визуального инспектора важен ответ `GET /api/workflow/catalog`. `WorkflowCompat.catalog()` строит его через `node_registry` и `graph_model` из форка. Ключ `models[].native_settings` создаётся в `plugins/wan2gp-wanflow-ui/node_registry.py:_native_settings` — в `shared/` его производителя нет.

Состав одного описания: `{key, label, type, min, max, step, choices?, custom?, disabled?, default?}`.

- Диапазоны и типы берутся из `shared/extra_settings.iter_defs(model_def, only_visible=True, guidance_phases=1)`.
- Видимость и флаг `custom` (значение хранится в `settings.custom_settings[key]`) приходят из `SettingDef`.
- В `node_registry` намеренно исключены пять ключей (`resolution`, `video_length`, `force_fps`, `batch_size`, `negative_prompt`), потому что Studio рисует их собственными специализированными контролами. Туда же в форке добавляются контролы сэмплера, кеша шагов, attention и разреженности внимания.
- Перечисления (`choices`) существуют только там, где `node_registry` собрал их вручную (`sample_solver`, `skip_steps_cache_type`, `skip_steps_multiplier` и т.д.), поскольку `SettingDef` в ядре не несёт списков enum и описаний.

Это означает, что **при правках `native_settings` в форке нужно сначала коммитить их в репозитории форка и лишь затем синхронизировать вендоренную копию** — иначе упадёт `test_vendored_sync.py`.

### 6.3 Хранение, валидация и форматы графов

- Сохранённые графы читаются и пишутся через `graph_store` форка (`slug` — идентификатор файла графа), пользовательские блоки — через `block_store` (`POST/DELETE /api/workflow/blocks[/...]`).
- Встроенные шаблоны (`templates()`) описаны программно внутри `workflow_compat.py` (узлы с типами `text` / generation и связями) — это готовые стартовые графы.
- Валидация графа делегируется логике форка (`validate` возвращает `{ok, errors[]}`).
- Импорт и экспорт поддерживают три формата:
  1. нативный формат WanFlow (`wanflow`);
  2. **ComfyUI API prompt JSON** (словарь узлов с `class_type`/`inputs` — распознаётся `_looks_like_comfyui`, разбирается через `_comfy_map` и `_import_comfyui`);
  3. **ComfyUI UI workflow JSON** (объект с массивами `nodes` и `links` — `_looks_like_comfyui_ui`, `_import_comfyui_ui` и экспорт `_export_comfyui_ui` с сопоставлением типов портов и слотов).

Ошибки импорта/экспорта возвращаются структурированно: `WorkflowImportError` → HTTP 422 с телом `{message, report}` (`report` содержит список несопоставленных узлов/ссылок); превышение лимита запусков → 429; невалидный граф при запуске → 400.

### 6.4 Исполнение запуска: поток и воркер

`start_run` (`workflow_compat.py:779`):

1. Нормализует граф через `graph_model.normalize_graph` и прогоняет валидацию.
2. Под общим `self._lock` (`threading.RLock`) проверяет число активных запусков: лимит **`MAX_ACTIVE_RUNS = 3`** конкурентных workflow-запусков. При превышении бросается `WorkflowLimitError`.
3. Создаёт запись запуска:
   - `status="running"`, начальный словарь `nodes` (`queued` для включённых узлов, `skipped` для выключенных `enabled=False`);
   - флаги `generation_started=False` и `cancel_requested=False`;
   - `events = deque(maxlen=400)` и счётчик `next_event`;
   - полный нормализованный `graph`, `graph_name`, `inputs`.
4. Регистрирует запись в `self._runs` и `self._run_order`, вызывает `_prune_runs()` и стартует daemon-поток `studio-workflow-<id8>` с `_run_worker`.

Внутри `_run_worker` (`workflow_compat.py:831`):

- Получается `session = self.host.get_session()` (та же ленивая `WanGPSession`, что и для прямых заданий).
- `_bind_session(session)` копирует атрибуты `_ui_local` (thread-local привязка Gradio: `call_id`, `defer_load_queue_trigger`, `bound_state`, `bound_gradio_context`) в текущий поток — чтобы нативный сабмит из воркер-потока работал с тем же контекстом, что и Gradio-вкладка плагина.
- Вызывается `runner.run_graph(...)` (где `runner` — модуль `graph_runner` форка):

  ```python
  outputs, variables = runner.run_graph(
      self.host, session, {}, graph, inputs,
      output_root=self._output_root,
      callback=progress,               # (status, value 0..100)
      cancel_check=lambda: record["cancel_requested"],
      node_callback=node_event,        # (node_id, state, result)
  )
  ```

- `node_event` пишет статус узла в `record["nodes"]` и отправляет событие `node`. Если узел вошёл в `running`, а его тип начинается с `generate`, `edit_` или `inpaint_`, выставляется `record["generation_started"] = True`.
- `progress` обновляет общий процент и текст, эмитит событие `progress`.
- При успешном возврате список `outputs` проходит через `_write_output_sidecar` — рядом с файлом создаётся `<output>.studio.json` со связью с `run_id`, именем и структурой графа. Сайдкар пишется **только для файлов внутри `output_root`** плагина (`plugins/wan2gp-wanflow-ui/workflow_outputs`), поэтому импортированные или чужие файлы не затрагиваются. Если у файла уже есть собственные метаданные ядра, существующий сайдкар не затирается (подробная логика в `test_history_location.py` и `test_run_history.py`).

### 6.5 Семантика отмены

Отмена работает кооперативно:

- `POST /api/workflow/runs/{run_id}/cancel` → `WorkflowCompat.cancel` ставит `record["cancel_requested"] = True` под lock и эмитит событие `cancel_requested`;
- `run_graph` получает `cancel_check` и периодически проверяет флаг между узлами и внутри этапов;
- если движок поднимает `InterruptedError` (или поток выходит с `cancel_requested=True`), статус фиксируется как **`cancelled`** даже тогда, когда на диске уже есть частичные результаты. В этом случае заполнено поле `partial=True`, а список частичных `outputs` сохраняется, чтобы пользователь мог забрать уже созданные файлы.

### 6.6 GPU lifecycle и сериализация релиза моделей

Правило владения: загрузкой и выгрузкой моделей управляет нативный runtime WanGP и механизмы WanFlow. Studio принимает решение, когда инициировать релиз, и делегирует вызов функциям `runner.release_loaded_model` / `runner.release_workflow_models`.

Решение принимается в блоке `finally` воркера:

1. **Проверка по `generation_started`, а не по статусу узла.** К моменту выхода в `finally` терминальное состояние узла уже записано как `error`, `cancelled` или `done`. Флаг `generation_started` сохраняет факт, что генерационный узел действительно начинал исполнение.
2. **Критическая секция под общим `self._lock` вместе с проверкой соседей:**

   ```python
   with self._lock:
       others_active = any(other is not record and other.get("status") == "running"
                           for other in self._runs.values())
       if not others_active:
           if record["status"] in ("failed", "cancelled") and record.get("generation_started"):
               if callable(always_release):
                   always_release(self.host)          # безусловная выгрузка загруженной модели
           elif callable(honoring_release):
               honoring_release(self.host, graph)     # учитывает флаги выгрузки в самом графе
   ```

   Удержание lock во время самого вызова релиза сделано осознанно, хотя релиз медленный: `start_run` регистрирует новый запуск под тем же lock. Если отпустить lock между проверкой `others_active` и выгрузкой, новый запуск успеет начать загрузку модели, которую предыдущий воркер тут же выгрузит (гонка, закрытая в аудите V4.5 и покрытая `tests/test_release_paths.py`).
3. Любое исключение при релизе логируется и не портит уже выставленный терминальный статус запуска.
4. После релиза вызывается `_run_finished_callback(self.compact_run(record))` — персистентность в `studio_runs.json` — и эмитится событие `closed`.

### 6.7 SSE запусков workflow

`GET /api/workflow/runs/{run_id}/events` (`plugin.py:1163`) построен так же, как SSE заданий генерации: курсор из `?cursor=` или `Last-Event-ID`, выборка `workflow.events_after(run_id, position)` (до 400 последних событий в `deque`), шаг ожидания `0.35 с`, keep-alive каждые 15 с. Отличие: если запись запуска исчезла (например, вытеснена лимитом истории в памяти), генератор сразу отдаёт `event: end`.

---

## 7. Медиа-инфраструктура

### 7.1 Корни индексации

Метод `self._media_roots()` собирает список каталогов:

1. Пути из `server_config`: `save_path`, `image_save_path`, `audio_save_path`, `mesh_save_path`.
2. Папки воркспейсов с выделенным хранилищем: перебираются `workspaces/*.json`, и если запись имеет `"storage_mode": "dedicated"` и поле `folder`, этот каталог (относительный разрешается от `workspaces/`) добавляется в корни.
3. Каталог `plugins/wan2gp-wanflow-ui/workflow_outputs`, если он существует.

Это позволяет Media Center видеть результаты как ручной генерации в галерее WanGP, так и файлов из отдельных рабочих папок и запусков графов.

### 7.2 `MediaIndex`: инкрементальность и границы памяти

- Индекс хранит только факты файлов (`name`, `size`, `mtime`, классификация типа по расширению). Байты изображений, видео и аудио в индексе не хранятся.
- Каталог сканируется по `os.scandir` + `stat`: если mtime подкаталога не изменился, его прежний список детей переиспользуется без перелистинга. Полный reconcile (полный обход с перечитыванием изменённых файлов) выполняется при `refresh(force=True)` и периодически не реже `full_scan_interval` = **60 с** — это нужно, потому что перезапись содержимого существующего файла сама по себе mtime родительского каталога не меняет.
- Кеш извлечённых метаданных инвалидируется парой `(mtime_ns, size)`.
- Типы контента: `image` (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tif`, `.tiff`), `video` (`.mp4`, `.mkv`, `.webm`, `.mov`, `.avi`, `.m4v`), `audio` (`.wav`, `.mp3`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.aac`), `3d`/mesh (`.glb`, `.ply`), `world` (`.wgpworld`), `app` (`.wgpapp`).
- Метаданные извлекаются лениво при запросе конкретного файла: тяжёлые парсеры метаданных WanGP импортируются внутри функций, а не на верхнем уровне модуля. Для `.wgpworld` читается zip-архив с манифестом и настройками сцены, возвращается краткая сводка мира.
- Идентификатор медиа `media_id_for(path)` — первые 16 hex-символов SHA-1 от `os.path.normcase(os.path.abspath(path))`. HTTP-маршруты `/api/media/{media_id}...` принимают id, а не произвольный файловый путь от клиента.

### 7.3 Миниатюры, файл и прогрев импорта

- `GET /api/media/{id}/thumbnail` проксирует общий движок миниатюр `shared.deepy.thumbnails` (JPEG). Studio не пишет собственных файлов превью на диск.
- `GET /api/media/{id}/file` отдаёт исходный файл потоком (`FileResponse`) для воспроизведения и скачивания — сервер не читает его целиком в память.
- В `create_web_app()` сразу стартует daemon-поток `studio-thumbnail-warmup`, который заранее импортирует `shared.deepy.thumbnails`. В комментарии указана точная причина: холодная цепочка импорта занимает около 20 с, и первая отрисовка галереи шлёт две дюжины запросов миниатюр одновременно — без прогрева все они встали бы на одном import lock и исчерпали пул потоков `run_in_threadpool`.

### 7.4 Загрузка файлов (`POST /api/media/upload`)

- Принимает `multipart/form-data` с полем `file`. Тип определяется по расширению только в категориях изображений, видео и аудио; загрузка произвольных расширений, а также 3D/архивов через этот эндпоинт не разрешена (отвечает HTTP 400).
- Имя файла санитизируется в `_safe_upload_name`: берётся `basename`, недопустимые для файловых систем символы (`\/:*?"<>|`) и управляющие коды заменяются на `_`, обрезаются пробелы и точки по краям, stem ограничивается 120 символами.
- Запись идёт в подходящий выходной каталог WanGP. При совпадении имени `_unique_destination` подбирает имя `name (1).ext`, `name (2).ext` и т.д. — существующий файл не перезаписывается.
- Потоковая запись идёт во временный файл `.upload-<uuid>.tmp` в целевой папке с ограничением **`MEDIA_UPLOAD_MAX_BYTES = 512 МБ`** (при превышении — HTTP 413 и удаление временного файла). После успешной записи файл переименовывается в целевое имя, регистрируется/подхватывается индексом, и клиент получает в ответе `id` медиа для немедленного запроса миниатюры.
- Удаление из индекса и диска выполняет `DELETE /api/media/{media_id}`.

---

## 8. Интеграции с внешними плагинами: уровни, `environment`, SendTo

### 8.1 Уровни интеграции и лицензионная дисциплина

Плагин придерживается явной модели (`docs/INTEGRATION.md`):

- **L1** — только глубокая ссылка на штатную вкладку плагина (и чтение декларативного `sendto.json`, если он есть). Без импорта кода и без копирования.
- **L2** — вызовы внутри процесса через реестр плагинов или устойчивый контракт. Применяется, если у плагина есть явная лицензия, позволяющая такое взаимодействие.
- **L3** — вендоринг кода (копирование внутрь Studio). Применён к коду Apache-2.0 (`wan2gp-wanflow-ui` канвас).

Реестр известных интеграций (`KNOWN_PLUGINS` в `plugin.py:185`):

| Плагин | Уровень | Лицензия | Что делает Studio |
|---|---|---|---|
| `wan2gp-wanflow-ui` | L2 + вендоринг канваса | Apache-2.0 | Каталог, раннер графов, `node_registry.native_settings`, блоки, графы |
| `wan2gp-status-pro` | L2 (только данные) | Public domain | Ориентируется на те же источники телеметрии; UI плагина не модифицирует |
| `models_manager` | L2 (встроенный) | WanGP Community 2.0 | Каталог/инвентарь моделей; деструктивные операции с файлами остаются в UI Models Manager |
| `ImageSuite-Wan2GP` | L1 + SendTo | WanGP Community 2.0 | Переход на вкладку (и `?studio_image_editor=1`), передача медиа по `sendto.json` |
| `wan2gp-lora-manager` | L1 | Не заявлена | Только ссылка — никакого импорта и копирования из-за отсутствия лицензии |
| `wan2gp-queue-editor` | L1 | Не заявлена | Только ссылка; работа с очередью идёт через `WanGPSession` |

### 8.2 Реестр возможностей `GET /api/environment`

Эндпоинт собирает единый реестр для экранов Settings, навигации, зависимостей Models и Workflow:

- Для каждого `KNOWN_PLUGINS` определяет состояние: `enabled` (есть в `plugin_manager.get_all_plugins()`), `disabled` (папка на диске есть, в загруженных плагинах отсутствует) или `not_installed` (папки нет). Заполняет `version`, `integration`, `license` и список `capabilities`.
- Через `self._sendto.manifests()` читает `sendto.json` целевых плагинов. Если манифест найден, плагин получает дополнительную возможность `sendto.inbox` и поле `sendto` с описанием (вкладка, ключ инбокса, принимаемые виды медиа, список слотов).
- Все остальные загруженные плагины попадают в список с `integration: "native"` и `state: "enabled"` — Studio их не трогает, но не скрывает их существование.

### 8.3 Двухшаговый протокол SendTo

Проблема: HTTP-хендлер FastAPI не обладает Gradio-сессией конкретного пользователя и не может напрямую положить файл в `state` чужого плагина. Поэтому протокол разбит на парковку и доставку через открытый Gradio-UI:

```mermaid
sequenceDiagram
  participant U as Браузер пользователя
  participant F as FastAPI /studio/api
  participant R as SendToRegistry (RAM, TTL 120с)
  participant G as Gradio-вкладка WanGP (/ ?studio_sendto=...)

  U->>F: POST /api/media/{id}/sendto {plugin, slot}
  F->>F: проверка плагина enabled + sendto.json (accepts, слот)
  F->>R: park {path, slot, inbox_key, tab, labels}
  F-->>U: {handoff_id, url: "/?studio_sendto=<id>"}
  U->>G: переход на WanGP UI с query studio_sendto
  Note over G: SENDTO_BRIDGE_JS читает query, ищет скрытые #studio_sendto_token и #studio_sendto_trigger
  G->>R: JS опрашивает GET /studio/api/sendto/{id} (путь в ответе НЕ отдаётся)
  G->>G: заполняет token, кликает скрытую кнопку Gradio
  Note over G: _apply_sendto_handoff(state, handoff_id) вызывается Gradio с реальным state
  G->>R: take(handoff_id) — одноразовое изъятие
  G->>G: повторная проверка enabled и isfile; inbox_append(state, inbox_key, path, slot)
  G-->>G: запись delivery = "sent:<slot>" (или причина отказа)
  U->>F: опрос delivery
  Note over G: SENDTO_BRIDGE_JS находит вкладку целевого плагина по названию и кликает её → on_tab_select плагина забирает файл из инбокса в слот
```

Гарантии безопасности и надёжности:

- Запись изымается методом `take` ровно один раз; повторная обработка того же токена вернёт `expired`/`no longer pending`.
- Время жизни hand-off id — **120 секунд** (`DEFAULT_TTL_SECONDS = 120.0`). Размер хранилища ограничен.
- Несущий путь к файлу (`path`) **не отдаётся наружу** в ответах `GET /api/sendto/{id}`: используется `handoff.as_dict(include_path=False)` и возвращаются только метаданные назначения и статус `delivery`. Абсолютный путь проходит только внутри серверной памяти (`SendToRegistry` → Gradio callback → `state` плагина).
- Доставка проверяется повторно в момент записи в `state`: плагин могли выключить между парковкой и кликом (`disabled`), файл мог быть удалён (`missing-file`), `state` или ключ инбокса недоступны (`no-state`).
- Если мост не установлен (стартап раньше обновления Studio) или плагин не найден, интерфейс честно показывает ошибку с кнопкой ручного копирования пути.
- Файл `sendto.json` проверяется по полю `accepts` (плагин принимает изображение/видео/аудио) и по допустимым слотам — на стороне API, а не только скрытием кнопок в UI.
- Помимо SendTo, в `SENDTO_BRIDGE_JS` встроен второй мини-сценарий: при открытии `/?studio_image_editor=1` скрипт находит и активирует вкладку **Image Suite** — так работает переход «Image Editor» из бокового меню Studio.

---

## 9. Телеметрия и здоровье плагинов

### 9.1 `Telemetry`

- Источники: `psutil` (процент CPU, занято/всего RAM) и `pynvml` (имя GPU, загрузка SM, VRAM used/total, температура — то, что доступно в текущем драйвере). При недоступности NVML или отсутствии GPU секция отдаётся с маркером недоступности вместо выдуманных значений.
- Снимок кешируется на **1.5 с** под lock: одновременный опрос несколькими открытыми вкладками не вызывает лишних системных запросов.
- Помимо железа включает снимки активных Studio-заданий и последних запусков workflow (через переданные в конструктор колбэки `jobs_provider` и `workflow_provider`).
- Клиентский бюджет запросов: экран Resource Center опрашивает `/api/telemetry` раз в 2 с только когда он активен; всплывающая панель ресурсов — раз в 2 с только пока открыта; чип GPU в верхней панели обновляется раз в 15 с и только когда вкладка браузера видима (`popovers.js`).

### 9.2 `PluginHealthService`

- Обходит папки внутри `plugins/` и анализирует локальные git-метаданные (`subprocess` вызовы `git`, поэтому при старте и обычном обновлении таблицы сеть не дергается).
- По запросу `POST /api/plugins/health/refresh` (`fetch=True`) сканирует upstream с сетевым `git fetch` — скан выполняется в **фоновом потоке**, а HTTP-интерфейс сразу отвечает последним известным снимком, чтобы страница Plugins не зависала на таймаутах сети или SSH-аутентификации.
- Множество состояний `entry["state"]` покрывает все реальные жизненные ситуации папки плагина:
  - `built-in` (не git-клон), `no-remote` (git без `origin`), `unreachable` (нет пригодных ref `origin`);
  - `stale-refs` (fetch не прошёл, но старые ref позволяют оценить отставание), `upstream-gone` (репозиторий удалён/переименован на сервере);
  - `fork-detached` (есть локальные коммиты поверх умершего remote) и `fork-unavailable` (локальные коммиты при временной недоступности remote);
  - `current`, `behind`, `fork` (есть локальные коммиты поверх актуального `origin/<default>`), `fork-diverged` (есть и свои коммиты, и отставание от upstream).
- Каждая запись дополнительно несёт `wangp_compatible` (`True`/`False`/`None`), сопоставляя заявленный в плагине минимум версии WanGP с версией текущего ядра.
- **Автообновления плагинов из Studio нет** — экран даёт только диагностику и сигнализирует о состояниях через бейджи и счётчик «требует внимания» в навигации.

---

## 10. Фронтенд-архитектура

### 10.1 Статическая модульность и оболочка

Приложение обходится без JS-фреймворка: каждый файл — IIFE (`(() => { "use strict"; ... })()`), общение между модулями идёт через явные свойства на `window.WanGPStudio*`. Прямой зависимости от сборщика нет, а стабильность имён глобальных объектов и `id` проверяется статическими тестами `tests/test_frontend_static.py` (которые, например, сверяют, что каждый `src`/`href` из `index.html` существует на диске и что в `canvas.html` присутствуют все контейнеры, ожидаемые хостом).

Порядок `<script defer>` гарантирует, что к моменту выполнения `generate.js` уже существуют `WanGPStudio` (из `studio.js`), `WanGPStudioMedia`, `WanGPStudioParameters`, `WanGPStudioParameterState` и `WanGPStudioControls`.

### 10.2 Навигация `VIEW_CONFIG` и маршрутизация хешей

В `studio.js` все экраны описаны одной таблицей `VIEW_CONFIG` (`studio.js:599`):

| Ключ | Хеш URL | Секция DOM | Поведение |
|---|---|---|---|
| `workflow` | `#workflow` | базовая сетка Workspace (`section: null`) | Рабочее пространство графа с канвасом и инспектором |
| `dashboard` | `#dashboard` | `dashboard-view` | Вызов `WanGPStudioDashboard.activate()` |
| `generate` | `#generate` | `generate-view` | Вызов `WanGPStudioGenerate.activate()` |
| `gallery` | `#gallery` | `gallery-view` | Вызов `WanGPStudioGallery.activate()` |
| `imageeditor` | `#imageeditor` | `imageeditor-view` | Переход на Image Suite / управление состоянием L1 |
| `models` | `#models` | `models-view` | Каталог моделей |
| `queue` | `#queue` | `queue-view` | Реестр задач |
| `resources` | `#resources` | `resource-view` | Вызов `WanGPStudioTelemetry.activate()` |
| `plugins` | `#plugins` | `plugins-view` | Здоровье плагинов |
| `settings` | `#settings` | `settings-view` | Интеграции и версии |

Старые ссылки совместимы через `HASH_ALIASES`: `#library` и `#media` ведут в `gallery`, `#history` — в `queue`.

`setView(view)` переключает видимость секций (`section.hidden`), активную кнопку меню (класс `.active` и `aria-current="page"`), классы режима на `document.body` (`generate-mode`, `queue-mode` и т.д., которые задают специфическую сетку экрана в CSS), обновляет breadcrumb и меняет URL-хеш через `history.replaceState` без перезагрузки страницы. При переходе в `workflow` или `queue` сразу вызывается перерисовка и обновление задач.

Периодические опросы в ядре оболочки ограничены условиями видимости (`studio.js:815`):

- раз в **5 с** `refreshTasks()` вызывается, только если `!document.hidden` и открыт экран Queue **или** счётчик активных задач `#queue-nav-count` показывает наличие активных задач;
- при событии `visibilitychange` (вкладка снова видна) список задач обновляется немедленно;
- раз в **30 с** вызывается лёгкий `probeHealth` (`/api/health`).

### 10.3 CSS-слой 1.7: новая раскладка на прежней разметке

В `index.html` навигация по-прежнему описана как `<aside class="sidebar">` с четырьмя группами `<nav class="primary-nav">` (`WORKSPACE`, `LIBRARY`, `MANAGE`, `SYSTEM`) и всеми прежними `id` кнопок.

Слой 1.7 превращает эту колонку в горизонтальную верхнюю панель **средствами CSS**, не переписывая HTML-дерево (`studio.css`):

```css
.sidebar { flex-direction: row; align-items: center; min-height: 56px; border-right: 0; border-bottom: 1px solid var(--line); }
.sidebar .primary-nav { display: contents; }
```

`display: contents` растворяет контейнеры групп в flex-потоке родителя, сохраняя каждую кнопку со своим `id` и обработчиками. Благодаря этому подходу ни один JS-селектор и ни один старый тест на структуру разметки не сломался.

Визуальная система опирается на блок CSS-токенов в конце `studio.css` (`--bg: #0b0e14`, `--panel: #121722`, `--accent: #7c5cff`, радиусы, тени и т.д.) и токены типографики (заголовки 22/14 px, подписи 12 px, метаданные 10.5 px, JSON 12 px — вместо прежних 7–9 px подписей). Второй файл `controls.css` содержит стили контролов параметров (поля, бейджи состояний, слоты), которые инлайнятся и внутрь iframe канваса.

### 10.4 Триада параметров: Schema → State → Controls

Это центральная абстракция Studio 1.7, разделяющая получение метаданных, хранение значений и отрисовку.

```mermaid
flowchart LR
  A["/api/models/{type}<br/>defaults, schema.metadata, presets, loras"] --> B["WanGPStudioParameters<br/>parameter-schema.js"]
  C["/api/workflow/catalog<br/>native_settings, resolution_choices, capabilities"] --> B
  B --> D["Список дескрипторов<br/>{key, label, type, min, max, choices, custom, section}"]
  E["Объект settings модели<br/>(единственный источник значений)"] <--> F["WanGPStudioParameterState<br/>parameter-state.js"]
  D --> G["WanGPStudioControls<br/>controls.js"]
  F --> G
  G -->|"mount(container, handlers)"| H["DOM инспектора<br/>Generate или Workflow iframe"]
  H -->|"change(key, value)"| F
  E -->|"полный объект включая неизвестные ключи"| J["JSON editor + POST /api/jobs"]
```

#### Источники данных и их приоритет

- **Дефолты значений** — только из `defaults` эндпоинта `/api/models/{type}` (заводские настройки ядра). Схема никогда не подменяет значения собственными «умными» дефолтами.
- **Диапазоны, шаги, типы и видимость** — из `native_settings` каталога workflow (обёртка над `extra_settings.SettingDef`).
- **Границы длительности видео** — из `schema.metadata` ответа модели: `frames_minimum`, `frames_steps`, `frames_maximum` (вычисляется `shared/api.py` только для видеомоделей) и `fps`.
- **Пресеты и профили** — из `presets.settings[]` и загрузки конкретного пресета через `GET /api/models/{type}/settings?setting_id=...` (поддерживаются id вида `accelerator_profile:…`, `preset:…`, `user_settings:…`). Ответ объединяется с дефолтами через `session.merge_settings_with_defaults` на сервере.

#### Правила `parameter-state.js`

- Объект `settings` не заменяется копией без чужих ключей: присваивание одного поля никогда не удаляет остальные.
- Если у дескриптора выставлен `custom: true` (пришедший из `SettingDef.custom`), значение пишется в `settings.custom_settings[key]`, а не на верхний уровень.
- Сброс (кнопка Reset у поля, сброс секции или полный сброс) восстанавливает заводское значение WanGP и при этом сохраняет все незнакомые схеме ключи.
- При смене модели ключи, которые новая модель не поддерживает, не вырезаются молча: им присваивается статус `unsupported` с бейджем *Not supported*, и их список показывается в уведомлении над JSON-редактором.

#### Приоритет состояний поля (`stateOf(key, {inherited, unsupported})`)

| Приоритет | Статус | Проявление в UI | Как применяется |
|---|---|---|---|
| 1 | `unsupported` | Текстовый бейдж «Not supported», ключ перечислен в уведомлении | Поле сменило модель, ключ сохранён в `settings`, но модель его не объявляет |
| 2 | `inherited` | Бейдж «From node», контрол заблокирован (`disabled`), кнопка Reset скрыта | Значение приходит по соединению от узла-предшественника на канвасе |
| 3 | `modified` | Бейдж «Modified» + индивидуальная кнопка Reset | Локальное значение отличается от заводского дефолта модели |
| 4 | `default` | Ничего лишнего не отображается | Значение совпадает с дефолтом |

Статусы всегда выражены текстовыми бейджами, а не только цветом (доступность и читаемость).

#### Особенности `controls.js`

- Функции построения HTML написаны чисто (строки без обращений к `document`), что позволяет `tests/test_parameter_ui.py` проверять и разметку, и приоритеты состояний под обычным Python/pytest без браузера. К DOM прикасается только `mount()`.
- При вводе текста в поле перерисовывается **только статус редактируемого поля**, а не весь инспектор — фокус и позиция курсора не теряются на каждом символе.
- Невалидное значение (вне диапазона, нечисловое, не из списка) показывает inline-ошибку и **не попадает** в объект `settings` до исправления.

### 10.5 Экран Generate (`generate.js`)

Собирает быструю генерацию без графа в две области (слева панель управления, справа большой предпросмотр с очередью под ним и доком в самом низу; ниже ширины окна 1025 px колонки складываются в порядке превью → список моделей → параметры):

- **Карточка модели + попап выбора**: аватар/бейдж вывода, имя, `model_type`, попап с поиском и фильтрами типа вывода; закрывается по выбору, клику вне и Escape. Если фильтр скрыл выбранную модель, карточка показывает `state.detail.model`, а не «Pick a model».
- **Карточка промпта**: маркер обязательности, кнопка-шестерёнка (прокручивает к полю `prompt_enhancer`, если оно есть в схеме модели), копирование, счётчик символов `N / лимит` (максимум из схемы модели или 2000 по умолчанию). Негативный промпт — свёрнутый `<details>` со счётчиком, который открывается сам, если в дефолтах модели уже задан непустой негативный промпт.
- **Карточка параметров**: сверху выбор пресета (`presets`) с загрузкой; ниже секции схемы компактной двухколоночной сеткой (двухколоночная сетка выбрана взамен трёхколоночной из макета из-за длинных реальных подписей `extra_settings` вроде *Masking Strength (the Lower the More Freedom…)*). Секционные подсказки в сетке скрыты, полные описания доступны в продвинутом JSON/подсказках.
- **Медиа-слоты и расширенные вложения**: единые роли `image` → `image_guide`, `video` → `video_guide`, `audio` → `audio_guide` (ключи совпадают с `ATTACHMENT_KEYS` ядра). Правила `media-picker.js` проверяют MIME в первую очередь и расширение как запасной вариант (некоторые системные диалоги отдают пустой MIME, а `.gif` валиден и как изображение). Файл чужого типа отклоняется сообщением, называющим оба типа, без изменения `settings`. Очистка удаляет ключ вложения и превью; замена — явное действие. Превью берётся по id из Media Index (`/api/media/<id>/thumbnail`); для путей из сохранённого пресета, которых ещё нет в индексе, рисуется нейтральный значок типа.
- **Двусторонний JSON**: показывает полный объект `settings` (включая неизвестные ключи и их число). Редактирование JSON с обратной связью обновляет контролы; непонятные Studio ключи переживают переключение полей и сбросы.
- **Split-кнопка Run**: основная кнопка отправляет `POST /api/jobs` с телом `{"settings": {...}}`, меню рядом содержит ровно три реальных действия (`data-run-action`): `submit` (запуск), `reset` (сброс к заводским настройкам модели) и `queue` (переход на экран очереди).
- **Область `preview.js`**: загружает одну страницу результатов из Media Index при активации экрана и после отправки задания — без постоянного polling. Вкладки All/Video/Image/Audio/World, встроенное воспроизведение видео/аудио, строка фактов и лента последних 24 элементов. Миры `.wgpworld` не встраиваются в `<iframe>` — показывается постер и ссылка на штатную галерею Worlds ядра.

### 10.6 Канвас в sandboxed srcdoc iframe

Workflow-канвас отделён от родительского окна в iframe со строгими атрибутами (`index.html:90`):

```html
<iframe id="workflow-frame" class="workflow-frame"
        sandbox="allow-scripts allow-pointer-lock allow-downloads" hidden></iframe>
```

Внимание: атрибут `allow-same-origin` намеренно отсутствует. Из-за этого документ внутри `srcdoc` имеет opaque origin и не может делать `fetch()` относительно своего origin или грузить внешние скрипты обычным путём. Поэтому `workflow.js` (`loadAssets`, `buildFrame`) собирает его из семи файлов, предварительно скачанных родителем с учётными данными (`credentials: "same-origin"`):

- вставляются шаблонные строки `/* WORKFLOWS_V2_CSS */` (объединение `canvas.css` и `controls.css`);
- начальные `graph` и `catalog` сериализуются в JSON → base64 и подставляются в `/* WORKFLOWS_V2_GRAPH */` и `/* WORKFLOWS_V2_CATALOG */` (base64 обходится без проблем экранирования кавычек и `</script>` внутри промптов);
- в `/* WORKFLOWS_V2_STATUS */` вставляется однострочный статус графа;
- в `/* WORKFLOWS_V2_JS */` склеиваются `parameter-schema.js` + `parameter-state.js` + `controls.js` + `canvas.js` (поэтому инспектор параметров узла внутри канваса рендерится теми же контролами 1.7, что и Generate);
- во всех JS- и CSS-вставках закрывающие теги `</script` и `</style` предварительно экранируются (`<\/script`, `<\/style`), чтобы они не разорвали HTML-блок `srcdoc`.

**Протокол `postMessage`** использует общий тип сообщения `WAN2GP_WORKFLOWS_V2`. Хост проверяет, что входящее сообщение пришло именно от окна текущего `state.frame.contentWindow` (`event.source !== frameWindow` отбрасывается).

| Направление | `action` | Назначение |
|---|---|---|
| Хост → канвас | `load_graph` | Загрузить новый граф в уже созданный iframe |
| Хост → канвас | `get_graph` (с `request_id`) | Рукопожатие готовности и чтение актуального графа из iframe |
| Хост → канвас | `add_media` | Добавить узел с медиа-файлом (из Media Center) |
| Хост → канвас | `media_selected` | Передать выбранный в медиа-диалоге файл конкретному узлу (`node_id`, `path`, `media_id`) |
| Хост → канвас | `node_status` | Обновить отображаемый статус/прогресс узла на канвасе во время запуска |
| Хост → канвас | `rename_graph` | Переименовать граф внутри iframe |
| Канвас → хост | `node_selected` | Сообщить о выделенном узле (для инспектора и состояния хоста) |
| Канвас → хост | `graph` (с `request_id`) | Ответ на `get_graph` |
| Канвас → хост | `save` и другие действия тулбара (`action` из `requestHost`) | Запрос сохранения/экспорта/запуска, принадлежащий уровню хоста |
| Канвас → хост | `pick_media` | Запрос открыть медиа-пикер для `node_id` и `kind` |

Поскольку слушатели `postMessage` внутри srcdoc устанавливаются асинхронно, передача графа и медиа сопровождается проверкой готовности. При передаче медиа из галереи используется ограниченный цикл повторных попыток `get_graph` (до 20 попыток с шагом 300 мс); если за это время канвас не ответил, очередь ожидающих медиа очищается с явным `toast` об ошибке, а не висит в памяти бесконечно.

Слой 1.7 добавил к канвасу клавиатурную доступность: узлы и порты фокусируемы с доступными именами, стрелки переносят выделение, Delete удаляет выбранное и передаёт фокус дальше, соединение можно начать и завершить клавишей Enter (`test_v17_canvas_keyboard.py`).

### 10.7 Экраны библиотеки и управления

- **Models (`models.js`)**: read-only каталог с фильтрами, доступностью моделей, пресетами, инвентарём установленных LoRA и метаданными. Генерационные действия отсюда лишь передают модель/настройки в Generate или Workflow. Удаление файлов моделей не предусмотрено — деструктивные операции оставлены во встроенном плагине Models Manager.
- **Media Center (`gallery.js`)**:
  - постраничная подгрузка (`PAGE = 200` элементов);
  - ограничение памяти: в JS-мапе удерживается ограниченное окно страниц вокруг вьюпорта; прокрутка далеко вниз вытесняет старые страницы из памяти, а при возврате назад они дозапрашиваются по сети;
  - селекция для массовых операций ограничена ≤ 1000 id;
  - лайтбокс с превью, фактами файла, метаданными и кнопками SendTo;
  - Upload Center: очередь локальных файлов с ограничением параллелизма **2** загрузки одновременно, прогресс через `XMLHttpRequest.upload.onprogress` (fetch не даёт прогресс отправки тела), повтор при ошибке и отмена;
  - передача выбранного медиа на канвас (`pendingMedia` → `postMessage add_media`) и через SendTo в другие плагины.
- **Queue**: единый список `/api/tasks` с фильтрами All/Active/Completed/Failed (`data-queue-filter`), миниатюрами из поля `media`, названием текущей фазы (`phase` / имя активного узла графа), полосой прогресса, действиями результатов, повтора и отмены. Для workflow-задач доступен просмотр/возврат графа через `/api/tasks/{id}/graph`.
- **Dashboard, Settings, Plugins, Resources**: описаны выше (опросы активны только при открытом соответствующем экране, кроме чипа GPU в топбаре).

---

## 11. Сводная карта HTTP API (`/cockpit/api/...`)

Все пути ниже указаны относительно префикса `/cockpit` и подтверждены декораторами в `plugin.py`. Документ SPA (`web/spa/index.html` с инъекцией `<meta name="studio-api-base" content="<root_path>/api/">`) отдаётся по `GET /` подприложения — в работающем WanGP это `/cockpit/?embedded=1`: запрос `/cockpit/` без `embedded=1` перехватывает `AddonNavigationMiddleware` ядра (по точному пути, ассеты и `/cockpit/api/*` проходят дальше) и отдаёт страницу запуска Gradio с вкладкой плагина. `GET /assets/<file>` отдаёт файлы собранного SPA из `web/spa/assets`. Все ответы `/api/*` уходят с `Cache-Control: no-store`; все ответы несут `X-Frame-Options: SAMEORIGIN` и `Content-Security-Policy: frame-ancestors 'self'`.

### Система, окружение, телеметрия

| Метод и путь | Ответ / назначение |
|---|---|
| `GET /api/health` | `{status, application, version, runtime, session}`; `session` — `ready` или `lazy` |
| `GET /api/environment` | Версия ядра и реестр плагинов: `state`, `integration`, `capabilities`, `license`, `sendto` |
| `GET /api/licenses` | Тексты лицензий для экрана Settings |
| `GET /api/telemetry` | Read-only снимок CPU/RAM/GPU и активности задач |
| `GET /api/plugins/health[?wait=1]` | Последний снимок здоровья плагинов; `wait=1` однократно обращается к remote |
| `POST /api/plugins/health/refresh` | Запуск фонового скана upstream (`git fetch` вне потока запроса), с cooldown |
| `GET /api/plugins/health/history` | История снимков проверок здоровья |

### Модели

| Метод и путь | Ответ / назначение |
|---|---|
| `GET /api/models` | Список моделей с фильтрами `q`, `family`, `inputs`, `output`, `availability` и постранично (`limit` до 500, `offset`) |
| `GET /api/models/summary` | Агрегированная сводка по каталогу (для Dashboard и навигации) |
| `GET /api/models/{model_type}` | Полный пакет модели: `model` (def без вызываемых функций), `metadata` (включая локальную доступность файлов и selection metadata), `schema` (`metadata`: границы кадров, fps), `defaults` (factory settings), `presets` (с выбранным пресетом), `native_settings`, `loras` |
| `GET /api/models/{model_type}/settings?setting_id=...` | Настройки конкретного пресета/профиля, объединённые с заводскими дефолтами |

### Медиа и SendTo

| Метод и путь | Ответ / назначение |
|---|---|
| `GET /api/media` | Страница списка медиа (`kind`, `q`, `sort`, `limit`, `offset`) |
| `GET /api/media/roots?force=` | Индексируемые корни и статистика последнего скана (режим incremental/full, длительность, переиспользованные каталоги); `force=true` — полный перескани |
| `GET /api/media/{media_id}` | Факты файла и извлечённые на лету метаданные (сводка для Worlds) |
| `GET /api/media/{media_id}/thumbnail` | JPEG-миниатюра из `shared.deepy.thumbnails` |
| `GET /api/media/{media_id}/file` | Поток исходного файла для превью или скачивания |
| `POST /api/media/upload` | Загрузка image/video/audio до 512 МБ (временный файл → атомарное имя) |
| `DELETE /api/media/{media_id}?confirm=true` | Удаление файла медиа вместе с `.json`-сайдкаром |
| `GET /api/sendto/targets` | Цели SendTo из `sendto.json` с учётом enabled и `accepts` |
| `POST /api/media/{media_id}/sendto` | Парковка hand-off id, тело `{plugin, slot}`, ответ с URL `/?studio_sendto=<id>` |
| `GET /api/sendto/{handoff_id}` | Статус доставки без раскрытия пути (`delivery`, метаданные цели) |

### Графы (собственный движок `graph/`, без внешних зависимостей)

| Метод и путь | Ответ / назначение |
|---|---|
| `GET /api/graph/status` | `{state: "available", engine: "studio-native", schema, version, node_types_v1, node_types_deferred}` |
| `GET /api/graph/catalog` | Каталог: типы узлов с портами (`available`, `deferred`, `reason`), модели с `native_settings`, `resolution_choices` и возможностями, сохранённые блоки |
| `GET /api/graph/templates` | 12 стартовых шаблонов (6 базовых, 6 пайплайнов), привязанных к установленным моделям и процессорам: `ready` / `missing` / `notes` (UX-001) |
| `GET /api/graph/workflows` | Список сохранённых графов (`slug`, `name`, `updated_at`, число узлов) |
| `GET /api/graph/workflows/{slug}` | Загрузка графа по slug |
| `POST /api/graph/workflows` | Сохранение нового графа, тело `{graph, name?}` |
| `PUT /api/graph/workflows/{slug}` | Перезапись графа с указанным slug |
| `DELETE /api/graph/workflows/{slug}` | Удаление сохранённого графа |
| `GET /api/graph/workflows/{slug}/export?format=studio\|comfyui` | Скачивание `.studio.json` или `.comfyui.json` |
| `POST /api/graph/import` | Импорт Studio IR, legacy-графа WanFlow, ComfyUI API или ComfyUI UI с отчётом `report` (`unsupported_nodes`, `warnings`, `migrated`, `partial`); если сопоставить нечего — 422 `{message, report}` |
| `POST /api/graph/validate` | `{ok, errors[], warnings[]}` без запуска |
| `POST /api/graph/blocks` · `DELETE /api/graph/blocks/{block_id}` | Сохранение и удаление переиспользуемых блоков; при передаче `interface` блок сохраняется как макро-рецепт (`kind: "macro"`) |
| `POST /api/graph/subgraphs/collapse` · `POST /api/graph/subgraphs/expand` | Чистые преобразования (без сохранения): построение макро-узла из `selected_ids` и развёртка макро в плоский Studio IR (WF-004) |
| `POST /api/graph/runs` | Старт исполнения `{graph, inputs?}` → `{run_id, status, nodes}`; 429 при лимите 3 активных |
| `GET /api/graph/runs/{run_id}` | Снимок запуска: статус, прогресс, состояния узлов, выходы, ошибки |
| `GET /api/graph/runs/{run_id}/events` | SSE запуска (`progress`, `node`, `complete`, `error`, `cancel_requested`, `closed`); возобновление по `Last-Event-ID` или `?cursor=` |
| `POST /api/graph/runs/{run_id}/cancel` | Запрос кооперативной отмены; уже готовые файлы сохраняются (`partial`) |
| `POST /api/graph/runs/{run_id}/repeat` | Повтор завершённого запуска по сохранённому `graph` и `inputs`; 409, пока запуск активен |

### Задания и задачи

| Метод и путь | Ответ / назначение |
|---|---|
| `GET /api/jobs` | Список заданий генерации (память + диск, до 50) |
| `POST /api/jobs` | Сабмит `{"settings": {...}}` → `{job_id, status}`; 429 при 50 активных |
| `GET /api/jobs/{job_id}` | Снимок одного задания |
| `POST /api/jobs/{job_id}/repeat` | Повтор с сохранённым `settings` (работает и для записей с диска после рестарта) |
| `POST /api/jobs/{job_id}/cancel` | `session_job.cancel()`; 409, если WanGP ещё не принял задачу |
| `GET /api/jobs/{job_id}/events` | SSE событий задания с поддержкой `Last-Event-ID` и `?cursor=` |
| `GET /api/tasks?summary=` | Объединённая лента до 50 задач (генерации + запуски графов) для экрана Queue; `summary=true` без полного `graph` |
| `GET /api/tasks/{task_id}/graph` | Снимок графа для задачи типа workflow |
| `POST /api/tasks/{task_id}/repeat` | Повтор workflow-задачи по сохранённому `graph` и `inputs` |

Маршруты `/api/workflow/*`, страницы `legacy*` и адаптер `workflow_compat.py` удалены в 2.0.0 и отвечают 404.

---

## 12. Лимиты, память и конкурентность (сводка)

| Параметр | Значение и место в коде |
|---|---|
| Максимальный размер загружаемого файла | 512 МБ (`MEDIA_UPLOAD_MAX_BYTES` в `plugin.py`, HTTP 413); та же граница проверяется на клиенте (`api/media.ts`) |
| Параллельные загрузки из Upload Center (браузер) | 2 (`features/media/uploadQueue.ts`) |
| Активные задания генерации | До 50 одновременно, при превышении HTTP 429 (`_start_job`) |
| Активные запуски графов одновременно | `MAX_ACTIVE_RUNS = 3` (`graph/runner.py`; `GraphRunLimitError` → HTTP 429) |
| Запусков в памяти | до 80; терминальные старше 3600 с вытесняются (`graph/runner.py`) |
| История заданий и запусков | по 50 терминальных записей в `studio_jobs.json` и `studio_runs.json`, атомарная запись `tmp` + `os.replace` |
| Списки `/api/tasks` и `/api/jobs` | до 50 записей |
| Буфер событий одного задания / одного запуска | `deque(maxlen=100)` / `deque(maxlen=400)` |
| Slug графа или блока | `^[a-zA-Z0-9_-]{1,80}$` (`graph/store.py`) |
| Ожидание остановки отменённого задания WanGP | 30 с (`graph/executor.py`); ffmpeg-процесс завершается с запасом 3 с (`graph/media_ops.py`) |
| Шаг цикла SSE (async sleep) и keep-alive | 0.35 с и 15 с |
| Переподключение SSE на клиенте | 1.5 с × 1.5 за попытку, не более 10 с, до 5 попыток (`api/sse.ts`) |
| Проверка задач в фоне на клиенте | 5 с, только если вкладка видима и (открыта Queue или есть активные задачи) |
| Health-проба / чип GPU / экран Resources | 30 с / 15 с / 2 с только на открытом экране или попапе; кеш телеметрии на сервере 1.5 с |
| Каталог моделей (Generate и Models) | `staleTime` 30 с, без опроса |
| Окно Media Center | `PAGE = 200`, в памяти не более 3 страниц (600 записей), выборка ≤ 1000 id |
| Полный reconcile Media Index | при принудительном refresh и по истечении 60 с с последнего полного скана |
| TTL и гарантия SendTo | 120 с, одноразовый `take`, повторная проверка прав и файла при доставке |

---

## 13. Точки сопряжения с ядром

При обновлении WanGP Cockpit опирается на следующие поверхности. Этот список полезен как чек-лист при ревью мёржей ядра.

| Поверхность | Где используется Cockpit | Тип |
|---|---|---|
| `WAN2GPPlugin.register_web_app`, `add_tab`, `request_global`, `request_component`, `add_custom_js`, `insert_after` | `plugin.py:setup_ui`, `_build_app_tab` | Документированный API плагинов |
| Навигация приложений ядра (WanGP ≥ 19.0): `app_url` и `fullscreen` в `plugin_info.json` равны `WEB_PATH` и истине; вкладка — iframe `.wangp-addon-web-view` с `data-src=".<path>/?embedded=1"`; `AddonNavigationMiddleware` и `syncWebViews` (`shared/utils/plugin_navigation.py`, `shared/gradio/app_navigation.js`) | Точка входа через вкладку WanGP UI, сообщение `{wangpWebView: "hidden" \| "shown"}` → `followHostVisibility` | Соглашение ядра о встроенных приложениях (так же устроены Showrunner, Soulmancer, Publications) |
| `self.deepy.web_session()` → `WanGPSession(webui_state=..., webui_append=True)` | `_get_session` | Документированная точка сессии плагинов (сам метод `web_session` возвращает внутренний `service._state` WebUI) |
| `session.get_model_def`, `get_model_settings`, `merge_settings_with_defaults`, `list_loras`, `list_model_metadata`, `get_model_selection_metadata`, `get_model_schema`, `get_default_settings`, `submit_task` | Маршруты моделей, `_start_job`, `graph/executor.py` | Публичные методы `WanGPSession` (`shared/api.py`) |
| `SessionJob.result()`, `SessionJob.cancel()`, колбэки `on_status`/`on_progress`/`on_preview`/`on_error` | `_start_job`, `graph/executor.py` | Публичный контракт `shared/api.py` |
| `exec_prompt_enhancer_engine` (ищется у адаптера хоста во время выполнения) | Узел `prompt_enhancer` в `graph/executor.py` | Факультативная способность: при её отсутствии узел завершается явной ошибкой |
| `app.plugin_manager.get_all_plugins()` | `_plugin_enabled`, `/api/environment`, `/api/sendto/targets` | Используемая всеми плагинами поверхность реестра |
| Модуль `wgp` в `sys.modules` → `wgp.release_model()` | `WanGPStudioPlugin.release_model`, вызывается `graph/runner.py` по флагам выгрузки | Модульный метод монолита |
| `shared.extra_settings.SettingDef` | `graph/native_settings.py` (диапазоны, шаги, видимость, `custom`) | Внутренний модуль ядра |
| `shared.deepy.thumbnails`, парсеры метаданных ядра в `media_index.py` | Миниатюры и факты медиа | Прямые внутренние модули ядра, импортируемые лениво |
| `workspaces/*.json` формат (`storage_mode == "dedicated"`, поле `folder`) и семантика `WorkspaceStore` | `_media_roots`, `_studio_state_dir` | Соглашение хранения ядра; история Cockpit вынесена в подпапку `workspaces/studio/` |

---

## 14. Тестирование и верификация

### 14.1 Юнит-тесты (`tests/`, pytest)

Команда запуска (окружение репозитория — `env_uv`):

```bash
env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests -q
```

Набору нужны закреплённые зависимости ядра, включая `diffusers==0.36.0`: `shared.utils` импортирует его при инициализации пакета, поэтому без diffusers сборка тестов падает ещё на этапе импорта.

| Тест-файл | Что проверяет |
|---|---|
| `test_spa_serving.py` | Раздача SPA под `/cockpit/` с корректной `studio-api-base` и заголовками для same-origin iframe, регистрация веб-приложения по `WEB_PATH` (`/cockpit`), запись навигации приложения (`add_tab`, `app_url`, `fullscreen`, минимальная версия 19.0, адрес iframe), `native_settings` без `wan2gp-wanflow-ui`; статические проверки соответствия фронта и бэкенда: адрес SendTo-моста, набор генерационных узлов, списки расширений, `release_model` |
| `test_cutover_and_sse_resume.py` | Синхронизация версии с `plugin_info.json`, отсутствие legacy-страниц и старой статики, защита `/assets` от path traversal, возобновление SSE по `Last-Event-ID` после разрыва соединения |
| `test_generate_stage2.py` | Бэкенд этапа 2: нестандартные контролы `custom_settings`, выбор `prompt_enhancer`, загрузка `.gif` |
| `test_jobs_sse.py` | Жизненный цикл заданий генерации, порядок событий SSE, сохранение истории после перезапуска, Repeat по сохранённым `settings` |
| `test_history_location.py` | Файлы истории строго в `workspaces/studio/` (регрессия падения Safe Mode из-за `WorkspaceStore`) |
| `test_graph_ir.py` | IR `wan2gp-studio-graph`: порты, топологический порядок, миграция legacy-графов WanFlow, хранилища графов и блоков |
| `test_graph_native_settings.py` | `native_settings` и порты узлов на реальных `defaults/*.json` без `wan2gp-wanflow-ui` |
| `test_graph_executor.py` | Исполнитель и `GraphRunner`: связывание узлов, пропуск выключенных, отмена с частичными результатами, выгрузка VRAM, `poseCamera` |
| `test_graph_api.py` | Маршруты `/api/graph/*` при выключенном `wan2gp-wanflow-ui` |
| `test_pose_targets.py` | Правила выбора целей для карты 3D-позы по определению модели |
| `test_media_index.py` | Инкрементальный скан, полный reconcile, кеш фактов, метаданные, Worlds |
| `test_media_index_perf.py` | Бенчмарк на 10k файлов по флагу `STUDIO_MEDIA_BENCH=1`; по умолчанию пропускается |
| `test_media_upload.py` | Санитизация имён, уникальные суффиксы, лимит 512 МБ (413), очистка `.tmp` при ошибке |
| `test_sendto.py` | Одноразовость токенов, TTL 120 с, отсутствие пути в HTTP-ответе, повторная проверка enabled/файла при доставке |
| `test_plugin_health.py` | Классификация git-состояний плагинов и `wangp_compatible` |
| `test_telemetry.py` | Снимок телеметрии, работа без NVML, кеширование |
| `test_model_center.py` | Агрегированные ответы моделей, пресетов и LoRA |

### 14.2 Браузерные E2E-тесты (`e2e/`, Playwright)

Отдельный набор: поднимает реальный uvicorn-сервер (FastAPI смонтирован на `/cockpit`, как это делает WanGP) и управляет headless Chromium. В обычный прогон `pytest tests/` не входит.

```bash
python -m playwright install chromium && python -m pytest plugins/wan2gp_studio/e2e -q
```

Каждый модуль заводит свой браузер. Fixture `browser` в `conftest.py` (`scope="session"`) держит контекст Playwright открытым между модулями, и второй sync-контекст в том же потоке отклоняется ошибкой `Playwright Sync API inside an asyncio loop`.

| Тест-файл | Что проверяет |
|---|---|
| `test_spa_generate.py` | Экран Generate: рендер нативных настроек, бейджи и валидация полей, JSON-редактор, пресеты с Undo, слоты медиа, Run → SSE → обновление превью; запросы уходят в `/cockpit/api/`, а не в корневой `/api/` |
| `test_spa_pose_camera.py` | 3D Pose & Camera: выбор цели, карта, пресеты, FOV, запись `image_guide` и `studio_pose_camera`, освобождение WebGL, восстановление при повторном открытии |
| `test_spa_workflow.py` | Редактор React Flow: узлы, связи, инспектор, сохранение и повтор |
| `test_spa_queue_media.py` | Queue, виртуализация Media Center, Upload Center, лайтбокс, нижний док |
| `test_spa_system_views.py` | Models, Dashboard, Resources, Plugins, Settings |
| `test_spa_cutover_resume.py` | Ручное переподключение `sse.ts` к живому серверу и раскладка при ширине `< 1025 px` |
| `test_spa_memory_budgets.py` | Бюджеты памяти в реальном Chromium (RSS рендерера и JS heap после GC) |
| `test_spa_embedded_tab.py` | Cockpit во вкладке WanGP: настоящая разметка вкладки в same-origin iframe на странице-хосте (Chromium принимает заголовки framing), пауза всех опросов по сообщению хоста `{wangpWebView: "hidden"}` и возобновление по `"shown"` |

### 14.3 Фронтенд

```bash
cd plugins/wan2gp_studio/frontend && npm test && npm run typecheck && npm run build
```

`npm test` — Vitest для чистых модулей (`api/client.ts`, `api/sse.ts`, `visiblePolling.ts`, `mediaRoles.ts`, `uploadQueue.ts`, `windowCache.ts`, `renderMaps.ts` и др.); `npm run typecheck` — `tsc --noEmit`; `npm run build` пересобирает `web/spa/`, результат коммитится.

### 14.4 GPU-приёмка

Реальная генерация на GPU (отмена на денойзе, возврат VRAM к базовому уровню, переключение моделей) проверяется отдельным ручным скриптом **`plugins/wan2gp_studio/scripts/gpu_acceptance.py`**: ненулевой exit code при провале любого контрольного пункта, в штатный pytest-прогон не входит.

### 14.5 Последний прогон

2026-12-26, GitHub Codespaces (Ubuntu 24.04, Python 3.11, torch 2.16 CPU), версия 2.1.0 (переименование в WanGP Cockpit, вкладка в WanGP UI): `pytest plugins/wan2gp_studio/tests` — 106 passed, 3 skipped; `pytest plugins/wan2gp_studio/e2e` (Playwright, headless Chromium) — 9 passed, включая вкладку во фрейме; Vitest — 59 passed; `tsc --noEmit` и `vite build` — без ошибок. GPU-приёмка и живой WanGP в этом прогоне не запускались: Gradio-вкладка, панель ядра над ней и страница запуска проверяются вручную.

---

## 15. Известные технические особенности

Зафиксированы честно, чтобы не вводить читателя в заблуждение о полноте поставки.

1. **Отложенные типы узлов.** `ai_analyze`, `prompt_engineer`, `mask_editor`, `magic_mask`, `compare_ab` перечислены в `DEFERRED_NODE_REASONS` (`graph/ir.py`): в каталоге они приходят с `available: false`, в палитру не попадают, а граф с таким узлом не проходит валидацию. `docs/PROMPT_ENGINEER.md` описывает задуманное поведение, а не существующий узел.
2. **Узел `prompt_enhancer`** зависит от способности хоста `exec_prompt_enhancer_engine`; если она недоступна, узел завершается ошибкой `WanGP native prompt enhancer engine is not available in this runtime.`
3. **Флаги выгрузки моделей** (`graph_settings`: `unload_each_model`, `unload_models` и др.) не имеют UI: они переносятся из сохранённых и импортированных графов и учитываются `graph/runner.py`.
4. **Сайдкары `<file>.studio.json`** пишутся только для файлов внутри `graph_outputs`; результаты генерации, сохранённые WanGP в другие папки, сайдкаров не получают.
5. **Встраивание опирается на соглашение ядра о приложениях (WanGP ≥ 19.0).** Вкладка `wan2gp_cockpit_app` грузит SPA в same-origin iframe `./cockpit/?embedded=1`; `app_url: /cockpit` и `fullscreen: true` в `plugin_info.json` делают адрес `/cockpit/` страницей запуска WanGP с этой вкладкой. Поэтому ответы разрешают framing только с того же origin (`X-Frame-Options: SAMEORIGIN`, `frame-ancestors 'self'`). Автоматически проверены вкладка, запись навигации, заголовки и пауза опросов по сообщению хоста (`test_spa_serving.py`, `e2e/test_spa_embedded_tab.py` в Chromium); сама Gradio-вкладка, панель ядра над ней и страница запуска проверяются только на живом WanGP. Встроенное SPA не вызывает `window.WanGPAddonNavigation.headerButton`, поэтому над фреймом остаётся панель ядра с кнопкой Full Screen. Переходы SendTo возвращают пользователя в корень WanGP с query-параметрами (`studio_sendto=<id>`, `studio_image_editor=1`), которые обрабатывает инжектированный `SENDTO_BRIDGE_JS`; из вложенного фрейма ссылка открывается в новой вкладке браузера; при глобальной смене версии Gradio поиск вкладок `tabByName` и якорь `gen_status` следует проверять вручную.
6. **Идентификаторы внутри кода сохраняют прежнее имя** (`wan2gp_studio`, `WanGPStudioPlugin`, `STUDIO_*`, `studio-api-base`, `wan2gp-studio-graph`, папка `workspaces/studio/`) — намеренно, ради совместимости сохранённых данных после переименования плагина в WanGP Cockpit.
7. **E2E пишет файл в репозиторий.** `e2e/test_spa_generate.py` сохраняет скриншот `docs/architecture/stage2-generate-e2e.png` относительно текущего каталога pytest; после прогона из корня репозитория он остаётся нетрекнутым файлом в рабочем дереве.
