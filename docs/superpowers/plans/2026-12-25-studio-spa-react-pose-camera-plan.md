# План реализации собственного SPA-фронтенда Studio с модулем позы и камеры

> **Ревизия 2026-12-25 (действующая стратегия): прямая перезапись `/studio/` по месту.**
> По решению пользователя отменяется параллельная раздача на `/studio/next/` (описанная ниже в §3.1 и Этапе 1): новый SPA сразу подключается на маршрут `/studio/` и раздачу `/studio/assets/`, собирается в `web/spa/`. Точка отката — git-тег **`studio-v1.8-legacy`** (создан на коммите `99bb0f33` и запушен в `fork`), откат делается через `git checkout studio-v1.8-legacy -- plugins/wan2gp_studio/plugin.py` или полный checkout тега.
> Старые файлы `web/index.html` и `web/assets/*.js` **не удаляются с диска на ранних этапах**: на них ссылаются статические тесты `tests/test_frontend_static.py` и `tests/test_parameter_ui.py`. Их удаление вместе со снятием legacy backend-маршрутов `/api/workflow/*` и `workflow_compat.py` происходит синхронно в эпоху Этапа 5A (когда свой движок `graph/` уже прошёл тесты) и окончательно на Этапе 7. До этого момента старые backend-маршруты остаются на сервере только ради тестов и внутренних связей (`/api/tasks` история), а новый SPA обращается исключительно к `/api/models/*` (с `native_settings` без форка) и будущим `/api/graph/*`.
> **Приняты дополнительные бюджеты памяти браузера и защиты от утечек** (раздел §11 ниже — нормативен для всех этапов).

**Дата:** 2026-12-25.
**Источник:** «Ниже — итоговый план.txt» (7 этапов, React 19, отказ от Gradio UI в браузере и от `wan2gp-wanflow-ui`, LAN без auth, 3D-манекен и камера с рендером PNG-карт) после технического ревью и сверки с кодом репозитория.
**Принятые решения:**
- Разработка ведётся **внутри `plugins/wan2gp_studio`** с переиспользованием её FastAPI-приложения, сервисов и сессии `WanGPSession`.
- Существующая Studio (`/studio/`) сохраняется в рабочем виде до достижения паритета и контрольной приёмки. Новый SPA-фронтенд поднимается параллельно по адресу **`/studio/next/`** и переводится на `/studio/` на финальном этапе.

Состояние окружения на дату плана (проверено выполнением):
- ядро: WanGP `v22.02` (merge-коммит `af25c553`), MMGP `5.3.0`, ветка `main`;
- Node.js `v24.21.0`, npm `11.12.1` (установлены на машине);
- Python: `env_uv/Scripts/python.exe` (3.11), pytest работает; существующий набор Studio собирает 150 юнит-тестов (последний прогон вместе с `shared/utils/tests`: 156 passed, 3 skipped).

---

## 1. Что исправлено относительно исходного `.txt`-плана

Эти пункты — выверенные по коду факты, на которых построена вся спека:

| Тема | В исходном плане | Проверенное состояние кода и принятое решение |
|---|---|---|
| **«Без Gradio»** | Без Gradio вообще | В браузере Gradio уже не используется (Studio — статический HTML/JS). Серверное ядро остаётся: `deepy.web_session()` создаёт `WanGPSession(webui_state=service._state, webui_append=True)` и будит очередь через `service.load_inline_queue`. Изменять цикл очереди `wgp.py` в рамках этого проекта не планируется |
| **«Без `wan2gp-wanflow-ui`»** | Замена `canvas.js` на React Flow и «свой графовый движок» на `/api/workflow/*` | Форк даёт бэкенду пять модулей (`graph_model`, `graph_store`, `block_store`, `node_registry`, `graph_runner`), а также `native_settings` в `/api/workflow/catalog` за `workflow_gate()`. Пишется **собственный бэкенд-пакет `plugins/wan2gp_studio/graph/`** с отдельными маршрутами `/api/graph/*`, чтобы текущие `/api/workflow/*` и тесты продолжали работать для старой Studio |
| **`native_settings` без форка** | Берутся из ядра без пояснения источника | В `shared/` производителя `native_settings` нет — его собирает `node_registry.py` форка из `shared/extra_settings.py` и полей `model_def`. Портируется в `graph/native_settings.py` и включается в ответ `GET /api/models/{model_type}` для нового SPA (чтобы Generate получал схему без обращения к форку) |
| **Базовые пути API** | `fetch('/api/...')` + `base: './'` | При монтировании на `/studio/` путь `/api/...` уходит в корень WanGP мимо `/studio/api/`. План: hash-роутер, `base: './'`, а базовый URL API приходит в `<meta name="studio-api-base">`, который подставляет FastAPI при отдаче `index.html`. В dev-режиме используется Vite proxy с переписыванием пути — без CORS и отдельного сервера |
| **Загрузка карты позы** | `media_id` → в `image_guide` | `POST /api/media/upload` возвращает `{"item": {"id", "path", ...}}`. В `settings.image_guide` (и `image_start`) кладётся **строка пути `item.path`**, никогда `media_id`. `item.id` нужен клиенту для миниатюры `/api/media/{id}/thumbnail` |
| **Повторный препроцессинг позы** | PNG-поза через `image_guide` сразу управляет моделью | В `wgp.py:8124` `image_guide` открывается как изображение и превращается в `video_guide`. Буквы `P`, `D`, `S` и т.д. в `video_prompt_type` запускают препроцессоры (`process_map_video_guide`: `P→pose`, `D→depth`, …, `video_guide_processes = "OPEDSLCMU"`). Отрисованный скелет прошёл бы повторный DWPose. Вводится матрица совместимости моделей/режимов и три режима применения карты (§7) |
| **JSON позы в `custom_settings`** | Поза хранится в `settings.custom_settings` | `custom_settings` в `wgp.py` — ключуемое по `setting_id` пространство модельных слотов (`CUSTOM_SETTINGS_MAX = 5`) и `SettingDef.custom` ключей. Для сцены заводится отдельный верхнеуровневый ключ **`settings["studio_pose_camera"]`** (версионированный JSON). `_normalize_task` в `shared/api.py` сохраняет неизвестные ключи, а Studio снимает копию `settings` до `submit_task` — Repeat восстанавливает сцену. В графе состояние лежит в `node.data.poseCamera` |
| **SSE `EventSource`** | Передача `Last-Event-ID` из JS-обёртки | Конструктор `EventSource` не принимает кастомные заголовки. Браузер сам шлёт `Last-Event-ID` при встроенном реконнекте; при ручном переподключении клиент добавляет `?cursor=<lastId>`. При получении `event: end` обязателен вызов `eventSource.close()` — иначе встроенный автореконнект браузера будет бесконечно открывать завершённый стрим |
| **Лимит 512 MB** | Отклонять `> 512 MB` | Точная константа сервера: `MEDIA_UPLOAD_MAX_BYTES = 512 * 1024 * 1024` (536 870 912 байт, 512 MiB). Предпроверка на клиенте использует это число |
| **LAN и аутентификация** | Свой сервер на `0.0.0.0` + CORS или прокси | WanGP по умолчанию стартует с `--no-auth` (`shared/authentication/__init__.py:30-31`), флаг `--listen` открывает сервер в LAN. SPA монтируется внутрь того же FastAPI-приложения Studio — сеть, порт и настройки auth наследуются от ядра, CORS в проде не нужен |
| **React 19 и Three.js** | `Three.js` + `@react-three/fiber` | Для React 19 фиксируется `@react-three/fiber` линейки **v9** (v8 рассчитан на React 18). Единичные тесты TS — Vitest; E2E — Python Playwright в существующей папке `e2e/` плагина, чтобы весь приёмочный контур запускался через `env_uv` |

Лицензионная чистота переноса кода: `wan2gp-wanflow-ui` распространяется под **Apache-2.0** (`LICENSE`, `THIRD_PARTY_NOTICES.md` в папке форка). Перенос отдельных алгоритмов (`_native_settings`, нормализация/валидация графа, топологический порядок, схема портов) в наш код разрешён лицензией при сохранении текста Apache-2.0 и указания источника в `THIRD_PARTY_NOTICES.md` плагина Studio.

---

## 2. Структура каталогов и пакетный состав

Вся работа размещается внутри `plugins/wan2gp_studio/`.

```text
plugins/wan2gp_studio/
├── frontend/                        # Исходники React SPA (Node-окружение только для разработки/сборки)
│   ├── .gitignore                   # node_modules/, coverage/ (web/spa НЕ игнорируется)
│   ├── package.json                 # scripts: dev, build, typecheck, test
│   ├── package-lock.json            # фиксируется в git для воспроизводимой сборки
│   ├── tsconfig.json
│   ├── vite.config.ts               # base: './', outDir: '../web/spa', proxy для dev
│   ├── index.html                   # шаблон с маркерами <!--STUDIO_BOOT_META-->
│   └── src/
│       ├── app/
│       │   ├── App.tsx              # оболочка, навигация, хоткеи, toast-регион
│       │   ├── routes.tsx           # карта разделов (hash-маршруты #/...)
│       │   └── providers.tsx        # QueryClientProvider, ErrorBoundary, Theme
│       ├── api/
│       │   ├── client.ts            # fetch-обёртка (timeout через AbortController, разбор detail, no-store)
│       │   ├── sse.ts               # EventSource-обёртка (Last-Event-ID / ?cursor=, event: end → close)
│       │   ├── types.ts             # TS-интерфейсы моделей, настроек, задач, графов, медиа
│       │   ├── models.ts            # /api/models*, native_settings
│       │   ├── jobs.ts              # /api/jobs, /api/tasks, repeat, cancel
│       │   ├── graphs.ts            # /api/graph/* (новый собственный движок графов)
│       │   ├── media.ts             # /api/media*, XHR upload с прогрессом
│       │   └── system.ts            # health, environment, telemetry, plugins/health
│       ├── features/
│       │   ├── parameters/
│       │   │   ├── schemaAdapter.ts # чистая функция → ParameterDescriptor[]
│       │   │   ├── parameterState.ts# чистые функции чтения/записи/статусов (Vitest)
│       │   │   ├── mediaRoles.ts    # чистые правила MIME/расширений (.gif, лимит 512 MiB)
│       │   │   └── ParameterForm.tsx# React-компоненты полей (React.memo по ключу поля)
│       │   ├── pose-camera/
│       │   │   ├── PoseCameraModal.tsx# модалка 3D-вьюпорта (монтируется только когда открыта)
│       │   │   ├── rig.ts           # скелет манекена: иерархия костей, лимиты суставов (чистые функции)
│       │   │   ├── presets.ts       # пресеты поз и ракурсов камеры, матрица видов
│       │   │   ├── renderMaps.ts    # рендер Pose / Depth / Silhouette в PNG через WebGLRenderTarget
│       │   │   ├── poseTargets.ts   # выбор допустимого режима применения по данным модели
│       │   │   └── usePoseUpload.ts # PNG → POST /api/media/upload → путь в settings + studio_pose_camera
│       │   ├── generate/            # GenerateView, ModelPicker, PromptCard, JsonEditor, PreviewPanel
│       │   ├── workflow/             # редактор на @xyflow/react
│       │   │   ├── nodes/           # кастомные React Flow узлы по типам нашего IR
│       │   │   ├── validation.ts    # клиентская проверка циклов/портов (быстрый отклик до сервера)
│       │   │   ├── GraphInspector.tsx# инспектор выбранного узла на ParameterForm
│       │   │   └── useRunStream.ts  # подписка SSE на /api/graph/runs/{id}/events
│       │   ├── media/               # Media Center (оконный кеш), Upload Center (2 потока XHR), лайтбокс, MediaPickerDialog
│       │   ├── queue/               # QueueView на /api/tasks
│       │   ├── models/              # ModelsView (read-only каталог, пресеты, LoRA)
│       │   ├── dashboard/           # DashboardView
│       │   ├── resources/           # ResourcesView + попап телеметрии
│       │   └── settings/            # SettingsView (окружение, здоровье плагинов, лицензии, ссылка на legacy UI)
│       ├── components/
│       │   ├── layout/              # Topbar, GpuChip, SystemPopover, HelpPopover, MediaDock, NavRail
│       │   └── ui/                  # Button, Dialog, Popover, Badge, Field, Switch, Select, Slider
│       └── styles/
│           ├── tokens.css           # токены 1.7 из web/assets/studio.css (те же HEX/размеры)
│           └── app.css              # раскладка оболочки и экранов (адаптивный порог 1025px)
├── graph/                           # НОВЫЙ Python-пакет: собственный движок графов без форка
│   ├── __init__.py
│   ├── ir.py                        # типы узлов, порты, normalize_graph, validate_graph, topological_order
│   ├── native_settings.py           # порт сборщика native_settings на shared/extra_settings + model_def
│   ├── store.py                     # GraphStore и BlockStore (JSON в workspaces/studio/graphs|blocks)
│   ├── nodes.py                     # сборка task_settings из узла + рёбер, санация значений, подстановка переменных
│   ├── executor.py                  # исполнитель графа на WanGPSession (порядок, callback, отмена)
│   ├── comfy.py                     # импорт/экспорт ComfyUI (API prompt JSON и UI JSON) в наш IR
│   └── runner.py                    # обёртка жизненного цикла запуска Studio: потоки, RLock, события, релиз VRAM
├── web/
│   ├── index.html                   # СУЩЕСТВУЮЩИЙ фронтенд Studio — остаётся без изменений до cutover
│   ├── assets/...                   # существующие JS/CSS канваса — остаются до cutover
│   └── spa/                         # СОБРАННЫЙ бандл Vite (коммитится в git — см. §2.2)
├── tests/
│   ├── ...                          # все 150 существующих тестов остаются зелёными
│   ├── test_graph_ir.py             # НОВОЕ: IR, порты, топологический порядок, циклы, path traversal store
│   ├── test_graph_native_settings.py# НОВОЕ: native_settings без форка
│   ├── test_graph_executor.py       # НОВОЕ: исполнение на фейковой сессии, отмена, частичные результаты, релиз VRAM
│   └── test_graph_api.py            # НОВОЕ: маршруты /api/graph/* через FastAPI TestClient
└── e2e/
    └── test_spa_*.py                # НОВОЕ: Python Playwright E2E нового SPA
```

В пакете `graph/` имя модуля в спеке выше — `executor.py` (исполнитель графа). Бэкенд-маршруты новых графов подключаются в `plugin.py` (`/api/graph/*`), рядом с существующим `WorkflowCompat`.

### 2.1 Версии зависимостей (`package.json`)

Фиксируем явные диапазоны, чтобы установка была воспроизводимой (`npm ci` по `package-lock.json`):

| Пакет | Диапазон | Причина |
|---|---|---|
| `react`, `react-dom` | `^19.0.0` | Целевой фреймворк |
| `three` + `@types/three` | `^0.17x.0` (актуальная стабильная на момент `npm install`, зафиксированная в lock) | 3D-сцена манекена |
| `@react-three/fiber` | `^9.0.0` | Ветка v9 обеспечивает совместимость с React 19 |
| `@xyflow/react` | `^12.0.0` | Графовый редактор на React Flow v12 |
| `@tanstack/react-query` | `^5.0.0` | Кеш каталогов моделей, пресетов, деталей модели |
| `zustand` | `^5.0.0` | Стейт редактора графа и локального UI-состояния (поза, открытая модалка, выбранные вкладки) |
| `vite`, `@vitejs/plugin-react` | Vite `^6` или `^7` (стабильная линейка на момент установки) + соответствующий plugin-react | Сборка и dev-сервер с proxy |
| `typescript` | `^5.6` / `^5.7` | Строгий typecheck (`strict: true`) |
| `vitest` | Стабильная версия, совместимая с выбранной версией Vite | Быстрый запуск тестов чистой TS-логики без браузера |

Сборка статики: `npm run build` выполняет `tsc --noEmit && vite build`. Папка `web/spa/` содержит только минифицированные ассеты Vite (`assets/index-<hash>.js`, `assets/index-<hash>.css`, `index.html`) и добавляется в git через обычный `git add` (папка `plugins/wan2gp_studio` с подчёркиванием не попадает под игнор `plugins/wan2gp-*`).

### 2.2 Почему собранный `web/spa/` коммитится в репозиторий

Плагины в WanGP ставятся клонированием git-репозитория или архивом из плагин-менеджера. Пользователь на своей машине не должен ставить Node.js и запускать `npm ci`. Поэтому собранный `web/spa/` едет вместе с кодом плагина. В `package.json` и CI/тесте контроля свежести фиксируется правило: любой коммит, меняющий `frontend/src/`, должен содержать и пересобранный `web/spa/`. Проверку свежести можно реализовать скриптом `npm run build -- --manifest-check` или сравнением git-дерева после сборки в pytest (`pytest.mark.skipif` если `node_modules` не установлены, чтобы машины пользователей не падали на этом тесте).

---

## 3. Маршруты, раздача SPA и сетевая модель

### 3.1 Маршруты внутри FastAPI Studio (`plugin.py`)

На этапах 1–6 существующая раздача `/studio/` (`index()` → `web/index.html`, `/assets` → `web/assets`) остаётся **неизменной**.

Добавляются маршруты для нового SPA:

**Принятое соглашение по маршрутам и статике (одно, без дублирующих mount):**
- `app.mount("/next/assets", StaticFiles(directory=web/spa / "assets", check_dir=False), name="studio-spa-assets")` — монтируется при создании приложения с `check_dir=False`, чтобы отсутствие собранной папки не роняло старт WanGP до первого `npm run build`. Маршрут обслуживает только файлы ассетов (`/studio/next/assets/...`). Mount `/next` целиком не используется — только `/next/assets`, поэтому конфликтов путей нет.
- `@app.get("/next")` — возвращает `307 RedirectResponse` на `/next/` (относительный суффикс URL или `request.url_for("studio-spa-index")` + сохранение query `root_path`). Это гарантирует, что адрес документа всегда заканчивается на `/`, и относительные `./assets/...` из `base: './'` разрешаются браузером в `/studio/next/assets/...`, а не в `/studio/assets/...`.
- `@app.get("/next/", name="studio-spa-index")`:
  - если `web/spa/index.html` существует — читает файл, заменяет маркер `<!--STUDIO_BOOT_META-->` из исходного `frontend/index.html` на блок серверных `<meta>` и отдаёт `HTMLResponse` с `Cache-Control: no-store`;
  - если сборки ещё нет — отвечает `200` с простым HTML-экраном «SPA ещё не собрана: выполните `cd plugins/wan2gp_studio/frontend && npm ci && npm run build`», чтобы ссылка в консоли не давала 404 до первой сборки.

Использовать `StaticFiles(html=True)` для самого `index.html` нельзя: он отдал бы файл напрямую без подстановки серверного `<meta name="studio-api-base">`. Поэтому HTML отдаёт явный роут, а статика идёт через отдельный mount `/next/assets`.

**На этапе cutover (Этап 7, после приёмки паритета):**
- корневой `GET /` подприложения переключается на выдачу собранного `web/spa/index.html` с тем же механизмом вставки `<meta>`;
- mount `/assets` переключается на `web/spa/assets` (совпадает с `./assets/` из `base: './'` при адресе `/studio/`);
- старый UI на переходный период доступен по `/studio/legacy/` с отдельным mount `/legacy/assets` и принудительно вставленным `<base href="<префикс-studio>/">` в его HTML (подробнее в Этапе 7, §9).

Поскольку внутри SPA используется **hash-роутер** (`#/generate`, `#/workflow` и т.д.), путь документа в браузере всегда остаётся `/studio/next/` (или `/studio/` после cutover). Хеш не влияет на разрешение относительных путей.

### 3.2 Базовый URL API без бага `/api/...`

При отдаче `index.html` сервер вставляет:

```html
<meta name="studio-api-base" content="/studio/api/">
```

Значение `content` вычисляется на сервере из `request.scope.get("root_path", "")` и mount-пути подприложения (учитывая `root_path` WanGP при работе за обратным прокси или на нестандартном префиксе). Клиентский `api/client.ts` читает его один раз:

```ts
const raw = document.querySelector<HTMLMetaElement>('meta[name="studio-api-base"]')?.content || '../api/';
export const API_BASE = raw.endsWith('/') ? raw : raw + '/';
export function apiUrl(path: string): string {
  return API_BASE + path.replace(/^\/+/, '');
}
```

Так `apiUrl('models')` при `/studio/next/` даёт `/studio/api/models`, а при cutover на `/studio/` — тот же `/studio/api/models` благодаря meta-тегу от сервера. Для ссылок на медиа и SSE используется тот же `apiUrl(...)`.

### 3.3 Режим разработки (`npm run dev`)

`vite.config.ts`:
- `base: './'`, `server: { host: true, port: 5173 }` (для проверки с другого устройства LAN можно открыть и dev-порт, но основной проверяемый адрес — `/studio/next/` на сервере WanGP);
- proxy Vite:
  - ключ `/studio/api` или `/api`: target `http://127.0.0.1:<wan_port>` (порт читается из env `WANGP_DEV_URL` с дефолтом `http://127.0.0.1:7860`);
  - `rewrite`: `path.replace(/^\/api/, '/studio/api')`;
  - в dev `index.html` получает fallback `<meta name="studio-api-base" content="/api/">` (вставляется в исходный `frontend/index.html` только для dev и перезаписывается сервером при сборке/отдаче — реализация: маленький плагин Vite `studioBootMeta` в `vite.config.ts`, заменяющий маркер на `/api/` при `command === 'serve'` и оставляющий `<!--STUDIO_BOOT_META-->` при `command === 'build'`).

При этом prod и dev ходят по одному коду `client.ts` и не требуют CORS middleware на сервере WanGP.

### 3.4 Сеть и аутентификация

- Backend остаётся подмонтированным на сервер WanGP через `register_web_app("/studio", ...)`.
- LAN-доступ получается штатным запуском ядра: `python wgp.py --listen` (по желанию `--server-port PORT`). `0.0.0.0` открывается в самом WanGP, SPA и API доступны по `http://<LAN-IP-ПК>:<port>/studio/next/`.
- В WanGP по умолчанию `--no-auth`. Если администратор явно включит `--auth`, SPA тоже окажется за этой авторизацией автоматически — фронтенду не придётся реализовывать обход. В исходном требовании «LAN без auth» соответствует стандартный запуск без `--auth`.
- В настройках (`Settings`) SPA показывает текущий базовый URL сервера, путь API и ссылку на старую Studio (`/studio/`) на время миграции.

---

## 4. Клиентский слой API и SSE

### 4.1 `client.ts`

- Базовый `apiUrl(path)` из §3.2; заголовки по умолчанию `Accept: application/json`, для JSON-тел `Content-Type: application/json`; кеширование запросов: `cache: 'no-store'` (совпадает с заголовком `Cache-Control: no-store` серверного middleware).
- Таймаут через `AbortController`: для GET-каталогов и телеметрии — 15 с; для `POST /api/jobs` и `/api/graph/runs` — 60 с (сервер валидирует модель и ставит задачу в очередь в threadpool, обычно < 1 с, но при нагрузке потока нужен запас); для загрузки файлов через XHR — без короткого таймаута (файл до 512 MiB может идти долго), отмена кнопкой Cancel через `xhr.abort()`.
- Разбор ошибок `HTTPException(detail=...)` FastAPI приводит к единому классу `ApiError`:
  - если `body.detail` — строка → `message = body.detail`;
  - если `body.detail` — объект → `state = detail.state` (например, `"not_installed"`, `"limit"`), `message = detail.message`, `report = detail.report` (для ошибок импорта графа HTTP 422, где внутри `detail` лежит `{message, report}`), `fallback = detail.fallback` (объект с `href` и `label`);
  - `ApiError.status` хранит HTTP-код (404, 409, 422, 429, 503) — UI ветвится по `status` и `state`, а не по тексту ошибки.

### 4.2 `sse.ts`

Реализация над браузерным `EventSource`:

- URL события формируется через `apiUrl(...)` с параметром `?cursor=<lastEventId>`, когда `lastEventId > 0` и клиент открывает поток заново.
- На обычные кадры (`message` и типизированные события `progress`/`status`/`node`/`complete`/`error` — подписка и через `onmessage`, и через `addEventListener` на именованные типы, если сервер их шлёт как `data:` с `kind` внутри JSON — в Studio SSE сервер шлёт JSON с полем `event.kind`, поэтому основной канал — `onmessage`, а тип берётся из `JSON.parse(e.data).kind`):
  - извлекаем `id` из `e.lastEventId` → сохраняем в `lastEventId`;
  - передаём разобранное событие в колбэк подписчика.
- На серверный кадр `event: end` (`source.addEventListener('end', ...)`) — **сначала `source.close()`**, затем `onDone()` подписчика, флаг `closedByServer = true`. В `onerror` при `closedByServer` или `source.readyState === EventSource.CLOSED` никаких повторных открытий не выполняем.
- Логика реконнекта: встроенный автореконнект браузера (он сам пришлёт `Last-Event-ID`) допустим только при временных сетевых сбоях (`readyState === EventSource.CONNECTING`). Для ручного переподключения после закрытия/сбоя используется экспоненциальная задержка (0.5 с → 1 с → 2 с, максимум 5 попыток, общий потолок 5 с), каждый раз с явным `source.close()` старого экземпляра и открытием нового с `?cursor=<lastEventId>`.
- Метод возвращает дескриптор `close()`, который гарантированно закрывает `EventSource` и отменяет отложенный таймер реконнекта (вызывается в `useEffect` cleanup и при смене выбранного запуска/задания).
- Для заданий генерации нового SPA используется уже существующий `GET /api/jobs/{job_id}/events` (см. §8 Generate): сервер его полностью поддерживает, а плановый выигрыш — отсутствие polling задания.

---

## 5. Триада параметров (`src/features/parameters/`)

### 5.1 Источники данных (исправленные — без зависимости от форка)

Для экрана Generate SPA вызывает `GET /api/models/{model_type}` (один запрос на выбор модели). В `plugin.py` этот эндпоинт расширяется ключом **`"native_settings"`** (новое поле добавляется, старые ключи `model`, `metadata`, `schema`, `defaults`, `presets`, `loras` сохраняются — обратная совместимость полная).

`native_settings` на бэкенде собирается новой функцией `graph/native_settings.py:build_native_settings(model_def)`:
- обёртка `extra_settings.iter_defs(model_def, only_visible=True, guidance_phases=1)`;
- пропуск пяти ключей (`resolution`, `video_length`, `force_fps`, `batch_size`, `negative_prompt`) — их рисуют специализированные контролы Generate (как в текущей Studio);
- сбор сэмплеров (`model_def.get("sample_solvers")`), кешей шагов (`tea_cache`, `mag_cache`, `spectrum_cache`, `first_block_cache`, пороги из `skip_steps_multiplier_choices` — значения отдаются как числа, а label — как подпись, в согласии с нашим серверным фиксом `choice_value`), режимов внимания (`get_override_attention_modes` из модуля `wgp` + `custom_attention_modes` модели) и `attention_sparsity`;
- переносимая логика портируется из `node_registry.py:_native_settings` (Apache-2.0, с пометкой источника).

Дополнительно для кнопок пресетов разрешений: в `plugin.py` уже вызван `request_global("get_resolution_choices")` (`plugin.py:350`), поэтому можно добавить `resolution_choices` в `/api/models/{model_type}` через существующую функцию ядра (или использовать варианты из `defaults`/преобразование `resolution` через существующие правила разрешения из `shared/resolutions.py` — предпочтительнее явно вызывать `get_resolution_choices` хоста, чтобы не дублировать формат `WxH` и групп).

Поля и их источники в `schemaAdapter.ts`:
- дефолты значений — строго `defaults` ответа `/api/models/{type}`;
- диапазоны, шаги, тип, видимость, флаг `custom` — из `native_settings`;
- границы кадров и fps — `schema.metadata` (`frames_minimum`, `frames_steps`, `frames_maximum`, `fps`);
- ядро UI-ключей (`resolution`, `video_length`, `force_fps`, `batch_size`, `negative_prompt`) — собственные дескрипторы адаптера с диапазонами кадров из `schema.metadata` и списком `resolution_choices`;
- LoRA (`activated_loras`, `loras_multipliers`) — используют данные `loras` ответа и существующий формат `loras_multipliers` ядра (whitespace/`|`-токены).

### 5.2 Правила состояния (`parameterState.ts`) — без изменений по сути, тесты Vitest

- Функции работают с иммутабельными копиями `settings` и возвращают новый объект только при изменении значения.
- Запись поля с `custom: true` — в `settings.custom_settings[key]`; остальные — в `settings[key]`.
- Статусы с приоритетом сверху вниз:
  1. `unsupported` — бейдж «Not supported», ключ сохранён в `settings`, показан в уведомлении над JSON;
  2. `inherited` — бейдж «From node», контрол `disabled`, кнопка Reset скрыта (используется в инспекторе графа, когда порт соединён с выходом другого узла);
  3. `modified` — бейдж «Modified» + кнопка Reset;
  4. `default` — без бейджа.
- Все бейджи — текстовые (не только цветовые).
- При сбросе поля / группы / всех настроек заводские дефолты берутся из `defaults` модели, неизвестные схеме ключи и `studio_pose_camera` сохраняются.

### 5.3 `ParameterForm.tsx` и сохранение фокуса

- Каждое поле — отдельный компонент, обёрнутый в `React.memo` с компаратором по `value`, `descriptor`, `status` и `error`.
- Обновление при вводе текста/числа срабатывает локально на уровне строки поля (локальный draft-стейт компонента поля + коммит в объект `settings` на `blur` или при валидном значении, чтобы промежуточная строка `"-"` или `""` во время ввода числа не портила `settings`).
- Невалидное значение показывает inline-сообщение и не пишется в `settings`.
- Двусторонний JSON-редактор:
  - показывает полный `settings` включая неизвестные ключи и количество неизвестных ключей;
  - применяется по кнопке «Apply JSON» (или на blur после успешного `JSON.parse`), при синтаксической ошибке выводит позицию ошибки и сохраняет прежний `settings` без изменений;
  - при внешнем обновлении `settings` (сброс, загрузка пресета, смена позы) перезаписывает текст JSON, только если пользователь сейчас не находится в фокусе textarea с несохранённой правкой (иначе показывает кнопку «Обновить из формы» — защита от стирания текста, который человек набирает).

---

## 6. Бэкенд собственного графового движка `plugins/wan2gp_studio/graph/`

### 6.1 Зачем отдельный пакет и отдельный префикс `/api/graph/`

Чтобы новый SPA работал без `wan2gp-wanflow-ui` уже на этапах 2 и 5, а старая Studio и её тесты (`test_workflow_api.py`, `test_workflow_format.py`, `test_workflow_hardening.py`) продолжали проходить без правки, новый движок получает собственный URL-неймспейс `/api/graph/`. После cutover и удаления legacy UI маршруты `/api/workflow/*` и класс `WorkflowCompat` можно убрать одним отдельным коммитом.

Маршруты `/api/graph/*` не вызывают `workflow_gate()` и не импортируют модулей форка — их работоспособность не зависит от установленного WanFlow UI.

### 6.2 Формат IR графа (`ir.py`)

Собственный формат с полем `"schema": "wan2gp-studio-graph"`, `"version": 1`, `id`, `name`, `nodes[]`, `edges[]`, `groups[]` (опционально), `graph_settings` (например, `unload_models` / `unload_each_model` — флаги управления VRAM) и служебными `inputs`/`runtime_inputs` при необходимости.

**Узел IR:**

```json
{
  "id": "n1",
  "type": "generate_image",
  "title": "Generate Image",
  "enabled": true,
  "position": {"x": 320, "y": 180},
  "params": {"model_type": "qwen_image_21_turbo_7B", "prompt": "...", "num_inference_steps": 8},
  "poseCamera": null
}
```

`params` содержит ключи настроек WanGP + поля конкретного узла. `poseCamera` (и другие UI-поля узла при необходимости) лежит рядом с `params` внутри узла или в `params.poseCamera` — в спеке принято поле **`params.poseCamera` внутри `params`** для унификации сериализации узла; при сборке `task_settings` оно исключается санацией (список служебных ключей явно перечислен в `nodes.py`: `poseCamera`, `cache`, `ui_state` и т.п.).

**Ребро IR:**

```json
{
  "id": "e1",
  "source": {"node": "n1", "port": "image"},
  "target": {"node": "n2", "port": "image_guide"}
}
```

Хранение ребра в плоском виде с `source.node` / `source.port` / `target.node` / `target.port` — внутренний формат бэкенда (он совпадает с форматом связей в коде форка `_connected_values` и `effective_edges`, что упрощает порт алгоритмов и делает ручной разбор JSON простым). Конвертация в плоские `{source, sourceHandle, target, targetHandle}` для React Flow выполняется только в адаптере фронтенда `workflow/reactFlowAdapter.ts` — React Flow получает плоские id рёбер на вход, а при сериализации они собираются обратно.

**Порты и типы портов (`ir.py: node_ports(node, model_defs)`):**
- Направления: `in` / `out`. Типы портов: `image` (путь к файлу), `video` (путь), `audio` (путь), `media` (любой путь), `mask` (путь к маске), `text` / `prompt` (строка), `config` (словарь настроек — resolution/sampling/attention/reference_composition).
- Правило совместимости порта: `config` соединяется только с портом `config`; медиа-порты (`image`/`video`/`audio`) с другим медиа-портом совместимы по расширению файла/проверке типа (конкретная таблица допустимых соответствий фиксируется в `ir.py` и тестируется в `test_graph_ir.py`); `text`/`prompt` совместимы с текстовыми входами промпта узла генерации.
- Циклы запрещены (`topological_order` с детекцией цикла и списком id узлов в цикле). Выключенные узлы (`enabled=False`) не участвуют в блокирующих зависимостях для соседей по активной ветке? Правило фиксируем строгое и предсказуемое: выключенный узел получает статус `skipped`, а его выходы считаются отсутствующими — если по этому выходу на обязательный вход другого узла идёт ребро, валидация выдаёт предупреждение/ошибку в зависимости от обязательности входа. Это повторяет логику явного отказа вместо тихих сюрпризов.

### 6.3 Покрытие типов узлов: MVP и вторая очередь

По коду форка полный список обработчиков включает типы из `INPUT_NODE_TYPES`, `GENERATION_NODE_TYPES`, `PROCESS_NODE_TYPES`, `CONFIG_NODE_TYPES`, а также `prompt`/`text` (текстовый ввод), `prompt_enhancer`, `prompt_engineer`, `ai_analyze`, `mask_editor`. Чтобы не превратить Этап 5 в бесконечную перепись всех 1061 строк `graph_runner.py`, делим покрытие на две поставки:

**В поставку v1 нового SPA (обязательно для приёмки Этапа 5):**
- Входные (`INPUT_NODE_TYPES` = 6 типов): `input_image`, `input_video`, `input_audio`, `input_mask_image`, `input_mask_video`, `load_media`.
- Генерационные (`GENERATION_NODE_TYPES` = 7 типов): `generate_image`, `edit_image`, `inpaint_image`, `generate_video`, `edit_video`, `inpaint_video`, `generate_audio`.
- Конфигурационные (`CONFIG_NODE_TYPES` = 5 типов): `resolution_config`, `lora_stack`, `sampling_config`, `attention_config`, `reference_composition`.
- Текстовый узел промпта: `text` (или `prompt` — алиас к одному типу при нормализации, чтобы принимать и импортированные графы форка, где тип текста встречается как `prompt`; проверить точное имя типа текстового узла в `graph_model.py`/`graph_store` шаблонах при реализации Этапа 5 — в плане стоит задача сверить фактическое имя по шаблонам `templates()` и `examples/` форка до кодирования `ir.py`).
- Постобработка: `postprocess` (через публичные методы `session.submit_media_postprocessing` для `spatial_upsampling`/`temporal_upsampling`, `session.submit_audio_remux` и `session.submit_audio_postprocessing` — уже проверено, что все эти методы существуют в `WanGPSession` и возвращают `SessionJob`).
- Базовые медиа-операции без ML-весов: `last_frame`, `extract_frame` (один кадр через `wgp` / ffmpeg-утилиты ядра `shared/utils/`), `ffmpeg_concat`, `ffmpeg_mux_audio`, `ffmpeg_remove_audio`, `ffmpeg_trim`, `ffmpeg_resize`, `ffmpeg_fps` (через уже скачанный ядром ffmpeg; пути ffmpeg определяются через существующий helper ядра `shared/utils/` — при реализации найти точное имя helper-функции, не хардкодить путь).
- Улучшение промпта: `prompt_enhancer` — через существующий путь энхансера ядра (по аналогии с вызовом энхансера в сессии; на этапе реализации переиспользуем функцию энхансера хоста из `wgp`/`models`, если она требует Gradio progress-объект — адаптер прогресса берётся по образцу `_EnhancerProgress` в `graph_runner.py` форка).

**Во вторую очередь (после паритета v1, явно помечены в UI каталога как недоступные с пояснением):**
- `ai_analyze`, `prompt_engineer`, `mask_editor`, `magic_mask` (зависят от дополнительных моделей сегментации и AI-рантайма форка), `image_sequence`, `video_probe`, `compare_ab` (как самостоятельные выходные операции — при необходимости `video_probe`/`image_sequence` несложно поднять в v1, если для тестового шаблона они понадобятся; решение принимается при сверке шаблонов).

Все несопоставленные типы узлов при импорте старого или ComfyUI-графа попадают в `report.unsupported_nodes[]` с понятным сообщением, а не молча пропадают.

### 6.4 Сборка настроек узла и подстановка переменных (`nodes.py`)

Для генерационного узла функция `build_task_settings(node, inputs, workflow_settings, host) -> dict`:
1. Берёт базу `defaults` модели через `session.get_default_settings(model_type)` / хостовый `get_default_settings(model_type)` и перезаписывает значениями `node["params"]` (исключая `model_type` обрабатываем особо, служебные UI-ключи `poseCamera`/`cache` и ключи конфиг-портов).
2. Применяет `config`-узлы, подключённые по ребру в конфигурационный порт (`_apply_connected_configuration` по смыслу: словарь `params` конфиг-узла накладывается на `settings`, например `lora_stack` → `activated_loras` + `loras_multipliers`, `resolution_config` → `resolution`, `sampling_config` → ключи шагов/CFG/solver/flow_shift, `attention_config` → `override_attention`/`attention_sparsity`/`skip_steps_*`).
3. Маппит подключённые медиа-порты в ключи вложений WanGP `ATTACHMENT_KEYS` (`image_start`, `image_end`, `image_refs`, `image_guide`, `image_mask`, `video_guide`, `video_mask`, `audio_guide` и т.д.). Порты узла описаны в `ir.py: node_ports(node, model_defs)` и зависят от типа узла и `model_def` (для `edit_image` — `image_start`/`image_guide`, для `inpaint_image` — `image_start` + `image_mask`, для `generate_video` — `image_start`/`video_guide` по возможностям модели). Список портов хранится на сервере, чтобы фронт и движок никогда не расходились во входах узла.
4. Подстановка переменных в строковые параметры (`prompt`, `negative_prompt` и текстовые поля): синтаксис плейсхолдеров берётся из `graph_runner.py` форка (`substitute_variables` — при реализации проверить точный шаблон, например `{{node.port}}` / `{{variable}}` в модуле `runtime_engine`/`ai_runtime` форка, и портировать только регулярку подстановки с юнит-тестами на неизвестные плейсхолдеры — они остаются как есть или ошибаются по явному правилу).
5. Санация числовых настроек по образцу `_sanitize_native_settings`: числа приводятся к `float`/`int` (с сохранением целочисленности для integer-полей, если движок модели ждёт int), булевы/словари/пустые строки удаляются из соответствующих числовых ключей, чтобы генерация упала в понятную валидацию или взяла дефолт, а не `float(True)`.
6. Все пути медиа приводятся к абсолютным до `session.submit_task` (в `WanGPSession.submit_task` для этого уже есть `_absolutize_task_paths`, поэтому передаём строковые пути в параметрах — движок не должен передавать PIL-объекты или `media_id`).

### 6.5 Исполнитель графа и отмена (`executor.py`)

Функция `execute_graph(session, graph, runtime_inputs, *, output_root, on_progress, on_node, cancel_check, release_unload_model) -> GraphExecutionResult`:

1. Валидирует граф (`validate_graph`), строит топологический порядок `order`. Предварительная проверка обязательных входов и путей файлов до старта первого узла (`preflight`) — ошибка отсутствующего файла/незаполненного обязательного порта возвращается сразу со списком проблем.
2. Хранит результаты узлов `values: dict[node_id, dict[port, Any]]` и словарь строковых переменных для подстановки.
3. Итерирует узлы в порядке `order`:
   - если `cancel_check()` истинно — бросает `InterruptedError` до старта следующего узла;
   - если `node.enabled` ложно — `on_node(node_id, "skipped", None)` и переход дальше;
   - вызывает `on_node(node_id, "running", None)` и `on_progress(...)`.
4. **Ожидание `SessionJob` с отзывчивой отменой** (паттерн проверен в `SessionJob` и `_wait_job` форка, но используем только публичные методы):
   - `job = session.submit_task(task_settings, callbacks=cbs)`;
   - цикл `while not job.done`: при `cancel_check()` вызываем `job.cancel()` и дожидаемся завершения потока задания с ограниченным таймаутом (до 30 с на завершение денойза), затем выбрасываем `InterruptedError` независимо от исхода (чтобы статус запуска стал `cancelled`, а отмена подтверждена движком); без отмены — `time.sleep(0.1)` (в Python воркер-потоке сна достаточно 0.1 с);
   - страховка пробуждения очереди WebUI не требуется вручную трогать через приватный `_process_inline_queue`, потому что `WanGPSession` от `deepy.web_session()` уже привязан к `service.load_inline_queue` (`plugin_jobs.py:1109`). Дополнительно используем публичный метод `job.wait_for_webui_submission_or_completion(timeout=3.0)` для логирования диагностики задержки сабмита, если задача долго не попадает в очередь.
5. Результат генерации (`job.result()`): при `result.cancelled` → `InterruptedError`; при `result.success == False` → `RuntimeError` с первой ошибкой из `result.errors` (и полным списком в `errors` запуска); при успехе берём `result.generated_files` (пути строк) и раскладываем по выходным портам узла (`image`/`video`/`audio`/`output`) по расширению файла.
6. **Кеш повторных прогонов внутри одного запуска / повторного запуска** — необязателен в MVP v1 (в форке это `run_cache.RunStore` с сигнатурами узлов и воспроизводимостью seed). Помечаем как отложенную оптимизацию v1.1, чтобы не усложнять первую версию движка: каждый запуск исполняет активные узлы заново. Это надо явно отразить в UI подсказкой у кнопки повтора графа, чтобы пользователь знал, что кеш узлов пока выключен.
7. Возвращает список итоговых файлов запуска (`outputs` — выходные файлы узлов, у которых нет потребителей по выходному порту, либо явные выходы веток графа) и словарь `variables`.

Прогресс внутри генерационного узла передаётся наружу через `callbacks` (`on_progress` колбэка джоба: общий процент считается как взвешенная доля узла `(index - 1 + node_progress/100) / len(active_nodes) * 100` — монотонная общая шкала вместо скачков 0→100 на каждом узле).

### 6.6 Релиз VRAM и жизненный цикл запуска (`runner.py`)

Новый раннер переиспользует проверенную архитектуру текущего `WorkflowCompat._run_worker` и его инварианты, но опирается на наш `execute_graph`:

- Свой `_lock = threading.RLock()`, свой `MAX_ACTIVE_RUNS = 3`.
- Запись запуска (`run_record`) содержит те же поля, что сейчас: `id`, `status` (`running`/`completed`/`failed`/`cancelled`), `progress`, `message`, `nodes` (словарь `node_id → state`), `outputs`, `variables`, `errors`, `generation_started`, `cancel_requested`, `partial`, `created_at`, `updated_at`, `graph_name`, `graph` (снимок), `inputs`, `events` (`deque(maxlen=400)`), `next_event`.
- `generation_started` ставится в `node_callback` при входе узла с типом из `GENERATION_NODE_TYPES` в состояние `"running"`.
- В `finally` под общим `self._lock` (тем же lock, под которым `start_run` регистрирует новый запуск) проверяется `others_active`:
  - нет других активных запусков И (`status` в `("failed", "cancelled")` и `generation_started`) → безусловный релиз модели: `plugin.release_model()` (существующий метод `WanGPStudioPlugin.release_model` → `wgp.release_model()`, плюс очистка энхансера при необходимости);
  - нет других активных запусков И остальные случаи → релиз по флагам выгрузки самого графа (`graph.graph_settings` / флаги узлов, портированная функция `release_workflow_models`, проверяющая флаги `unload` в графе и вызывающая `plugin.release_model()`).
- Отмена: `record["cancel_requested"] = True` под lock; статус `cancelled` побеждает даже при частичных `outputs` (`partial=True`, список уже созданных файлов сохраняется и отдаётся пользователю).
- Сайдкар связи файла с запуском `<output>.studio.json` — сохраняем логику только для файлов внутри `output_root` (`_output_root` для нового движка задаётся в `graph/output/` или общем каталоге `workspaces/studio/graph_outputs/` — **принято**: `<workspaces_dir>/studio/graph_outputs/` — чтобы Studio больше не зависела от каталога чужого плагина `wan2gp-wanflow-ui/workflow_outputs`; `_media_roots()` в `plugin.py` дополняется этим каталогом, чтобы Media Center видел результаты нового движка).
- Персистентность терминальных запусков — в существующий `studio_runs.json` (формат записи совместим по полям с `/api/tasks`, а `id` запусков нового движка можно помечать полем `engine: "studio-native"` в записи, чтобы `/api/tasks` корректно доставал их `graph` и делал Repeat через новый движок). Здесь есть стык со старым `/api/tasks` и `/api/tasks/{id}/repeat`: чтобы не ломать старый UI, у нового движка **свои** маршруты `/api/graph/runs` + `/api/graph/runs/{id}/repeat`, а в общий `/api/tasks` записи нового движка попадают с явным полем `engine: "studio-native"`, и `POST /api/tasks/{task_id}/repeat` получает 3 строки диспетчеризации по `run.get("engine")` (старому типу не меняется ничего). Это сохранит единый экран Queue без потери старых тестов.

### 6.7 Хранилище графов и блоков (`store.py`)

- Каталоги: `<workspaces_dir>/studio/graphs/` и `<workspaces_dir>/studio/blocks/` (создаются через `mkdir(parents=True, exist_ok=True)` при обращении).
- Slug имени — нормализация `[^a-zA-Z0-9_-]+` → `-`, нижний регистр, до 80 символов, пустой → `"workflow"`. Если slug совпадает с зарезервированным или путём `..`, символы `.` вырезаются на этапе slug (буквально нет `.` в допустимом наборе — безопасно по построению). Все пути формируются как `root / f"{slug}.json"` и проверяются `resolve().parent == root.resolve()` (тест на path traversal в `test_graph_ir.py`).
- Запись атомарная через `<name>.tmp` + `os.replace`.
- Импорт старых графов пользователя (файлы из каталога `wan2gp-wanflow-ui` с `schema` `"wan2gp-wanflow-ui"` или `"wan2gp-workflows-v2"`) поддерживается функцией миграции `normalize_legacy_graph(payload)` внутри `ir.py` — переводит старые рёбра и поля узла в наш IR с записью в `report.migrated = True`. Сохранённые на диске файлы пользователя при чтении не перезаписываются без явного сохранения.

### 6.8 Таблица новых маршрутов `/api/graph/*`

| Метод и путь (`/studio` префикс) | Назначение и коды ошибок |
|---|---|
| `GET /api/graph/status` | Всегда 200: `{"state": "available", "engine": "studio-native", "version": 1}` (и список типов узлов, включённых в v1 vs отложенных) |
| `GET /api/graph/catalog` | Каталог типов узлов с портами (описаниями портов по типам генерации), моделями с `native_settings`, `resolution_choices`, `capabilities` и блоками из нашего `BlockStore` |
| `GET /api/graph/workflows` | Список сохранённых графов (slug, name, updated_at, число узлов) |
| `GET /api/graph/workflows/{slug}` | Загрузка графа по slug (404 при отсутствии) |
| `POST /api/graph/workflows` | Сохранение нового графа `{graph, name?}` → нормализованный граф + slug |
| `PUT /api/graph/workflows/{slug}` | Сохранение поверх slug |
| `DELETE /api/graph/workflows/{slug}` | Удаление по slug (только имя slug, никаких путей от клиента) |
| `GET /api/graph/workflows/{slug}/export?format=studio\|comfyui` | Скачивание JSON с `Content-Disposition` (формат `studio` — наш IR, `comfyui` — экспорт через `comfy.py`) |
| `POST /api/graph/import` | Импорт JSON (наш IR / legacy WanFlow / ComfyUI API / ComfyUI UI); 422 с `{message, report}` при неразрешимых ошибках, частичный импорт с `report.unsupported_nodes` если оставшийся граф валиден |
| `POST /api/graph/validate` | `{graph}` → `{ok: bool, errors: [...], warnings: [...]}` |
| `POST /api/graph/blocks` / `DELETE /api/graph/blocks/{block_id}` | CRUD пользовательских блоков из подграфов |
| `GET /api/graph/templates` | Набор стартовых шаблонов на нашем IR (6–8 практичных шаблонов: T2I → upscale, I2V, pose-map workflow с нашим модулем позы и т.д.) |
| `POST /api/graph/runs` | Запуск `{graph, inputs?}` → `{run_id, status, nodes}`; ошибки: 400 валидация, 429 лимит 3 запусков, 503 нет сессии WanGP |
| `GET /api/graph/runs/{run_id}` | Снимок запуска (статусы узлов, прогресс, outputs, errors; `graph` включается или доступен через `?full=true` — для простоты отдаём `graph` в снимке как сейчас в `snapshot` старого движка) |
| `GET /api/graph/runs/{run_id}/events` | SSE в формате Studio (`id:` + `data:` JSON, `event: end` в конце, keep-alive 15 с, `Last-Event-ID`/`?cursor=`) — полностью совместим с клиентским `sse.ts` из §4.2 |
| `POST /api/graph/runs/{run_id}/cancel` | Запрос отмены (`{"run_id", "status": "cancellation_requested"}`) |
| `POST /api/graph/runs/{run_id}/repeat` | Повтор завершённого запуска по сохранённым `graph` и `inputs` (409, если запуск ещё активен) |

---

## 7. Модуль управления позами и камерой (исправленный дизайн)

### 7.1 Принцип и безопасность GPU

Модуль целиком клиентский (React + Three.js через `@react-three/fiber`). Модалка `PoseCameraModal.tsx` монтируется в DOM **только когда открыта** (условный рендер `{open && <PoseCameraModal .../>}`), и полностью размонтируется при закрытии.

- `<Canvas frameloop="demand">`: кадры рендерятся только при изменении позы, камеры, пресета или при явном экспорте.
- Ресурсы сцены: геометрии примитивов манекена и материалы создаются один раз на жизненный цикл модалки (`useMemo`), в `useEffect` cleanup вызываются `.dispose()` у всех геометрий, материалов и текстур (`scene.traverse`), для рендер-таргетов — `.dispose()`. На размонтировании рендерера вызывается `renderer.dispose()` (R3F делает это при unmount) — при желании для гарантированного освобождения контекста браузером `renderer.forceContextLoss()`.
- Проверка памяти: `renderer.info.memory.geometries` и `textures` не растут при повторных сменах позы и при 10 открытиях/закрытиях модалки (проверяется в E2E через экспонированный диагностический хук `window.__studioPoseDiagnostics` только в сборке режима разработки или по флагу `?debug=1`).

### 7.2 Сцена манекена и камеры

- **Манекен** (`rig.ts`): иерархия групп Three.js, повторяющая человеческий скелет (таз → грудная клетка/шея/голова, плечи → локти → запястья, бёдра → колени → стопы). Рендерится капсулами/сферами сочленений и костей (узнаваемая фигура для стартовой/референс-картинки и чистый скелет для карты).
- **Ограничения суставов**: в `rig.ts` для каждой степени свободы задаются диапазоны углов в градусах (локти и колени не сгибаются в обратную сторону — min/max пары ограничены), движение сустава в UI идёт через слайдеры вращения вокруг осей или перетаскивание гизмо (TransformControls с ограничением по локальной оси либо слайдеры углов как основной детерминированный контрол — основной надёжный способ слайдеры, перетаскивание мышью для вращения камеры OrbitControls и позиции).
- **Камера**: PerspectiveCamera с позицией, точкой прицела (target) и FOV (диапазон 10–100°), пресеты ракурсов (фронт, профиль, 3/4, сверху, снизу, крупный план, полный рост), быстрый сброс кадрирования «вписать манекен в кадр». Состояние камеры сериализуется полностью (`position: [x,y,z], target: [x,y,z], fov: number`).

### 7.3 Рендер карт (`renderMaps.ts`)

Три вида карт:
1. **Pose (скелетная карта)**: фон чёрный (`#000000`), суставы — цветные точки, кости — отрезки/линии толщиной в пропорцию разрешению (при 1024×1024 толщина 3–5 px), цвета либо из стандартной палитры OpenPose COCO (левые/правые конечности разных тонов), либо контрастная фиксированная палитра (палитра зафиксирована в константах и проверена визуально; важно: формат карты помечается в JSON состояния как `palette: "openpose-coco"` или `"studio-contrast"`). Персонаж с манекена скрывается или подменяется линейным каркасом — карта содержит только скелетные связи на чёрном фоне.
2. **Depth (карта глубины)**: используется отдельный `MeshDepthMaterial` (или `ShaderMaterial` с паковкой нормализованной глубины в градации серого по нормированному диапазону глубины сцены, чтобы белый = ближе, чёрный = дальше — конвенция зафиксирована в коде и подписана в UI), без цветовых материалов манекена.
3. **Silhouette (силуэт)**: чистый белый силуэт фигуры на чёрном фоне (или RGBA с прозрачностью — в плане принято белый на чёрном PNG для совместимости с цветовыми препроцессорами).

**Техническая деталь рендера в PNG без артефактов:**
- Размер карты берётся из текущего разрешения генерации (`settings.resolution` вида `"WIDTHxHEIGHT"` → `width`, `height`). Если разрешение больше 2048 по большей стороне — ограничиваем длинную сторону 2048 с сохранением пропорций и точным округлением к чётному числу.
- Рендер идёт в `WebGLRenderTarget(width, height, { samples: 4 })` (мультисэмплинг для гладких линий скелета, без зубчатых краёв).
- После `renderer.render(scene, camera)` в **одной синхронной операции** читаются пиксели через `renderer.readRenderTargetPixels(target, 0, 0, width, height, buffer)` (WebGL переворачивает строки по Y — буфер переворачивается построчно в `Uint8ClampedArray`, это делается индексным циклом без canvas-растягивания).
- Данные копируются в `2D canvas` через `ImageData` и экспортируются через `canvas.toDataURL('image/png')` → Blob. `preserveDrawingBuffer: true` в `<Canvas gl={...}>` **не требуется** (чтение идёт из render target, а не из дефолтного буфера swapchain) — экономия памяти и отсутствие пустых кадров.
- Размер PNG обычно 50–500 КБ (чёрный фон + линии отлично сжимается zlib).

### 7.4 Привязка к настройкам и повторное редактирование (исправленный контракт)

При нажатии «Применить»:

1. Клиент рендерит выбранный вид карты в PNG Blob.
2. Загружает файл через `POST /api/media/upload` (клиент `media.ts` берёт обычный `fetch` или XHR — файл маленький, ~100 КБ, `fetch` достаточен, прогресс 0/100%). Сервер отвечает:
   ```json
   {"item": {"id": "16-hex-id", "path": "/abs/or/relative/path/file.png", "name": "...", "kind": "image", ...}}
   ```
   Сохраняем оба значения из `item`: `path` и `id`.
3. По выбранному режиму применения (§7.5) пишем в `settings` **строку пути `item.path`** в ключ вложения (`image_guide` / `image_start` / элемент списка `image_refs`).
4. Записываем версионированное состояние сцены в `settings["studio_pose_camera"]`:

   ```json
   {
     "version": 1,
     "mapKind": "pose",
     "palette": "openpose-coco",
     "applyMode": "image_guide",
     "videoPromptTypePatch": "",
     "resolution": "1280x720",
     "camera": {"position": [0, 1.2, 4.5], "target": [0, 0.9, 0], "fov": 45},
     "joints": {"shoulderL": {"x": 0.0, "y": 0.2, "z": -35.0}},
     "rendered": {"mediaId": "16-hex-id", "path": "...", "at": 1730000000}
   }
   ```

   При повторном открытии модалки компонент инициализирует `joints` и `camera` из `settings["studio_pose_camera"]`, если объект присутствует и `version === 1`. При смене модели `parameterState` не удаляет ключ `studio_pose_camera` (попадает в список неизвестных схеме ключей и сохраняется — именно поэтому тест сохранения неизвестных ключей важен).
5. **Repeat в очереди**: Studio при сабмите сохраняет в `_JobRecord.settings` полный слепок объекта `settings` *до* `session.submit_task` (проверено `plugin.py:1438`). Значит, ключ `studio_pose_camera` гарантированно сохраняется в истории `studio_jobs.json` и при восстановлении из Repeat снова попадает в `settings` открытого Generate.

### 7.5 Три режима применения и матрица совместимости

Карта позы/глубины никогда молча не подменяет смысл параметра. Пользователь выбирает режим в модалке (селектор «Применить как»), а интерфейс предлагает только поддерживаемые варианты для текущей модели:

| Режим (`applyMode`) | Что пишется в `settings` | Когда допустим и что делает модель |
|---|---|---|
| **`image_start`** — стартовый кадр | `image_start = item.path` | Модель поддерживает I2V / FL2VA стартовый кадр (`model_def` допускает start image). Подходит для 3D-манекена/сцены как композиционной основы; сырой скелет на чёрном фоне даст мрачную сцену — для старта лучше предлагается вид «Сцена манекена (цветная)» как четвёртый вариант картинки (отрендеренный манекен с материалом по умолчанию). Этот вид включаем как встроенный («Shaded mannequin preview») |
| **`image_refs`** — референс изображение | `image_refs = [...existing, item.path]` (формат хранения списка `image_refs` в `settings` берётся по правилам существующего `media-picker.js` / `generate.js` — проверяется в коде перед реализацией: список путей или строка) | Модель принимает reference images (проверка `image_ref_choices` / `metadata.inputs` модели). Модель использует карту/сцену как визуальный референс |
| **`image_guide` (Control)** | `image_guide = item.path` + опциональный набор букв `video_prompt_type` из матрицы | Только для явно проверенных пар `(model_type, режим)` из таблицы совместимости, построенной в ходе аудита на подэтапе 3.0. Безопасность проверяется кодом модели на предмет `skip_video_guide_preprocess` / прямого чтения гайда |

**Подэтап 3.0 — аудит совместимости перед кодированием загрузки в Control:**
- Изучаем `models/wan/wan_handler.py` (Fun Control, VACE, Uni3C, Camera/Control режимы — `video_prompt_type` буквы `P`, `D`, `S`, `V`, `C` и т.п., поле `video_guide_processes` и `skip_video_guide_preprocess` в `query_model_def`), `models/minimax_h3/minimax_h3_handler.py` и др. моделей с `video_guide_processes`.
- Ищем те модели/режимы, где модель ожидает **уже готовую карту** (через `skip_video_guide_preprocess` строку букв или собственный `custom_preprocessor` / флаг чтения файла в пайплайне).
- Результат аудита оформляется статическим табличным реестром `plugins/wan2gp_studio/pose_targets.py` (на бэкенде — проверяемый Python-словарь `{model_type или base_model_type: [{"mode_filter": "...", "target_key": "image_guide", "video_prompt_type_add": "...", "map_kind": "pose"|"depth", "note": "..."}]}`), отдаваемым клиенту в `GET /api/models/{model_type}` полем `pose_targets` (вычисляется на лету по `base_model_type` + `model_def` текущей модели). Фронтенд не хардкодит список архитектур у себя — он получает `pose_targets` от сервера вместе с описанием модели.
- Если `pose_targets` пуст или содержит только режимы Start/Reference, кнопка **3D Pose & Camera** у слота остаётся доступной, а внутри модалки переключатель «Control» показывает честное пояснение: модель прогоняет вход через собственный экстрактор позы/глубины, поэтому предлагается режим стартового кадра или референса. Так исключается молчаливое искажение пользовательского скелета повторным DWPose.

Для Workflow-медиаузла кнопка «Pose & Camera» открывает ту же модалку. При применении:
- путь карты ставится в параметр соответствующего входа узла (например `image` / `image_guide` в `params` медиа-узла или `params.image_guide` у генерационного узла), `studio_pose_camera` сохраняется в `params.poseCamera` узла;
- при сериализации узла в `task_settings` поле `params.poseCamera` вырезается санитайзером `graph/nodes.py` и в генерационный движок не передаётся.

---

## 8. Экранные модули SPA (уточнения к плану пользователя)

| Экран | URL-хеш | Ключевые требования и механизмы | Опросы и обновления |
|---|---|---|---|
| **Generate** | `#/generate` | Карточка модели + попап (TanStack Query на `/api/models`), промпт с лимитом из схемы, `prompt_enhancer` и кнопка enhancer-настроек, сворачиваемый негативный промпт, инспектор из `ParameterForm`, слоты медиа + кнопка Pose/Camera, двусторонний JSON, пресеты (`GET /api/models/{type}/settings?setting_id=`), split-кнопка Run (`submit` / `reset` / `queue`) | Без polling превью. При сабмите `POST /api/jobs` клиент получает `job_id` и подписывается на **`GET /api/jobs/{job_id}/events` через наш `sse.ts`**: живой статус задачи виден в мини-карточке очереди и по событию `complete` инвалидируется кеш превью (`preview.js`-аналог перезапрашивает 1 страницу Media Index). При уходе со страницы активная подписка либо продолжает жить в глобальном сторе очереди (одна на джоб), либо отслеживается через список активных задач — принято: **глобальный менеджер активных подписок на `/api/jobs/{id}/events`** (по одному EventSource на активный job), который живёт, пока задача активна и страница браузера открыта, и гарантированно закрывается на `event: end` |
| **Workflow** | `#/workflow` | React Flow (`@xyflow/react`) вместо iframe: панель типов узлов с поиском, кастомные узлы с портами (`Handle` с цветовой индикацией типа порта + текстовая метка), мини-карта и контролы масштаба, боковой инспектор узла на `ParameterForm` (с бейджем `From node` и `disabled` у полей, связанных ребром — статус `inherited` здесь реально работает на клиенте из стора рёбер!), кнопка Pose/Camera у медиа-узлов, CRUD графов и блоков через `/api/graph/*`, шаблоны, импорт/экспорт JSON (Studio и ComfyUI с отображением `report.unsupported_nodes`), клиентская валидация циклов до запроса в `/api/graph/validate` | Статусы узлов и прогресс — через SSE `/api/graph/runs/{id}/events` (`node` события обновляют цвет/бейдж узла в Zustand-сторе без пересоздания массива узлов: обновляется только `data.status` целевого id; `complete`/`error` закрывают SSE через `event: end` от сервера и делают `close()`). Отмена — `POST /api/graph/runs/{id}/cancel`, отображение частичных результатов при `partial=true` |
| **Media Center** | `#/gallery` | Сетка `PAGE = 200`, оконный кеш страниц (максимум K страниц вокруг вьюпорта в Zustand/памяти TanStack Query с ограничением `gcTime` и ручным вытеснением старых страниц — правило: не более 5 страниц × 200 = 1000 элементов в памяти, либо 3 страницы — фиксируем окно **3 страницы = 600 карточек** в RAM для гарантированного потолка; превью `<img loading="lazy">`), мультивыбор ≤ 1000 id, лайтбокс с метаданными и SendTo, Upload Center (очередь с максимум 2 параллельными XHR, `xhr.upload.onprogress`, retry, cancel, клиентская проверка расширения и `file.size <= 536870912`), переход в Generate/Workflow | По действиям пользователя и событиям инвалидации после завершения задач генерации/графов; постоянного таймера нет |
| **Queue** | `#/queue` | Единый список `/api/tasks` (генерации и графы с `engine`), фильтры All/Active/Completed/Failed, миниатюры из `media`, имя стадии/активного узла (`phase`), прогресс, Repeat (для `kind === 'generation'` → `/api/jobs/{id}/repeat`, для workflow → по `engine`: `/api/graph/runs/{id}/repeat` или legacy `/api/tasks/{id}/repeat`), Cancel (для генерации → `/api/jobs/{id}/cancel`, для новых графов → `/api/graph/runs/{id}/cancel`), ссылка «Показать граф в Workflow» | Раз в 5 с и только если `document.visibilityState === 'visible'` И (открыт экран Queue ИЛИ бейдж активных задач > 0); немедленный запрос при `visibilitychange` на visible |
| **Models** | `#/models` | Read-only каталог (TanStack Query кеш `staleTime: 30s`), доступность файлов модели, пресеты, установленные LoRA; действия «В Generate» и «Открыть в Workflow» (создаёт типовой узел генерации под модель и переводит на `#/workflow`) | По запросу и кнопке Refresh |
| **Dashboard** | `#/dashboard` | Сводка по числу моделей, активности, последним результатам, карточки быстрых переходов | Обновление раз в 5 с только при открытом экране Dashboard (`refetchInterval` TanStack Query управляется активностью экрана и `enabled`) |
| **Resources / Plugins / Settings** | `#/resources`, `#/plugins`, `#/settings` | Телеметрия с историей последних N замеров для простых графиков SVG/Canvas собственными компонентами (без внешней chart-библиотеки — SVG polyline на 60 точек лёгкий и не тянет зависимости), Plugin Health с ручным `POST /api/plugins/health/refresh` и поллингом обновления снимка пока идёт фоновый fetch (раз в 2 с, максимум 30 с), таблица `environment`, лицензии и уровни интеграций, ссылка на старую Studio и адрес backend | Телеметрия раз в 2 с только при открытом экране или открытом попапе ресурсов; чип GPU в топбаре — раз в 15 с, только при `document.visibilityState === 'visible'`; health `/api/health` — раз в 30 с при видимой вкладке |

Поведение всех периодических запросов при скрытии браузера централизовано: общий хелпер `useVisibleInterval(callback, ms, enabled)` проверяет `document.visibilityState` внутри тика и пропускает запрос, когда вкладка скрыта (для TanStack Query используется `refetchIntervalInBackground: false` — это штатная настройка TanStack Query v5, она уже ставит `false` по умолчанию, но фиксируем явно).

---

## 9. Поэтапный план реализации

Каждый этап заканчивается прохождением его критериев проверки. Коммиты делаются атомарно по этапам (или по небольшим логическим кускам внутри этапа) с префиксом `studio-spa: ...` (и `studio-graph: ...` для пакета `graph/`).

### Этап 1 — Каркас, бутstrap API/SSE, `native_settings` без форка

**Задачи:**
1. Создать `plugins/wan2gp_studio/frontend/` с `package.json` (React 19, `@react-three/fiber` ^9, `three`, `@xyflow/react` ^12, `@tanstack/react-query` ^5, `zustand` ^5, Vite, TypeScript `strict: true`, Vitest). Выполнить `npm install` и зафиксировать `package-lock.json`.
2. Настроить `vite.config.ts` (`base: './'`, `build.outDir: '../web/spa'`, `emptyOutDir: true`, dev-proxy `/api` → `http://127.0.0.1:<port>/studio/api`, плагин маркера boot-meta) и `npm run dev` с пробросом аргументов `--host`/`--port` (стандартное поведение Vite CLI).
3. Портируем `graph/native_settings.py` (логика `_native_settings` на `extra_settings` + `model_def`, `sample_solvers`, флаги кешей, `get_override_attention_modes` из хоста `wgp` с `try/except`) и `THIRD_PARTY_NOTICES.md` с лицензией Apache-2.0 и упоминанием источника.
4. В `plugin.py`:
   - добавить `native_settings` и `resolution_choices` в ответ `GET /api/models/{model_type}`;
   - добавить раздачу по схеме §3.1: редирект `GET /next` → `/next/`, роут `GET /next/` (`HTMLResponse` с серверной вставкой `<meta name="studio-api-base">` и фолбэком при отсутствии сборки) и mount `GET /next/assets` на `StaticFiles(directory=web/spa / "assets", check_dir=False)`;
   - зарегистрировать будущие `/api/graph/*` маршруты позже (на Этапе 1 достаточно `/api/graph/status`, который работает независимо от форка).
5. Написать базовый клиент `api/client.ts`, `api/sse.ts`, `api/types.ts`, `api/system.ts`, `api/models.ts` (пока методы models — проверка типов контракта).
6. Оболочка SPA: `tokens.css` (скопировать блок токенов из существующего `studio.css`), `App.tsx` (NavRail/топбар, GPU-чип, попап ресурсов, док медиа в заглушке до Этапа 4, роутер хешей `routes.tsx` с плейсхолдерами разделов и активной страницей-заглушкой статуса API), страница статуса/настроек с живыми `/api/health` и `/api/environment`.
7. Собрать `npm run build` → проверить наличие `web/spa/index.html`. Добавить `.gitignore` для `frontend/node_modules/`.
8. Тесты: Vitest на `client.ts`/`sse.ts` (mock `EventSource`: проверка `?cursor=`, `end → close`, отсутствие реконнекта после `end`); Python pytest на `/api/models/{type}` с новыми полями и `/studio/next/` meta-вставку.

**Проверка Этапа 1:**
- `npm run typecheck` без ошибок, `npm test` (Vitest) зелёный.
- WanGP запущен через `env_uv/Scripts/python.exe wgp.py --listen --server-port <port>` — с браузера основного ПК и с другого устройства в LAN открывается `http://<LAN-IP>:<port>/studio/next/`, отображаются реальные `/studio/api/health` и `/studio/api/environment`, запросы в DevTools идут на `/studio/api/...` (ни одного запроса на `/api/...` в корень).
- Существующая Studio по адресу `/studio/` открывается и работает как раньше; существующие 150 тестов Studio + новые pytest проходят.

### Этап 2 — Триада параметров и экран Generate

**Задачи:**
1. Перенести чистую логику адаптера и статусов в TS: `schemaAdapter.ts`, `parameterState.ts`, `mediaRoles.ts` (константа `MAX_UPLOAD_BYTES = 512 * 1024 * 1024`, MIME-first + расширение + `.gif`, вывод `settings.custom_settings` при `custom: true`). Покрыть Vitest: 100% веток статусов, сохранение неизвестных ключей и `studio_pose_camera` при сбросе/смене модели.
2. Реализовать `ParameterForm.tsx` (все типы: integer, number, string, boolean, choices-select, choices с numeric value, color/textarea при необходимости) с локальным обновлением строки и проверкой на смене модели (массовый пересчёт статусов `unsupported`).
3. Реализовать `GenerateView` и вспомогательные компоненты: `ModelPicker` (карточка + попап с поиском/фильтрами), `PromptCard` (лимит из схемы или 2000, шестерёнка `prompt_enhancer`, копия, негативный промпт `<details>`), карточка пресетов (список `presets` + загрузка через `GET /api/models/{type}/settings?setting_id=`), слоты медиа (роли `image_guide`, `image_start`, `image_end`, `video_guide`, `audio_guide`, `image_refs` — набор ролей зависит от `metadata.inputs`/`capabilities` модели; правила `image_refs` как списка путей проверить по `generate.js` до кодирования), двусторонний JSON с защитой несохранённого ввода, split-кнопка Run.
4. Глобальный `jobsManager` (Zustand + Map активных `EventSource`): подписка на `/api/jobs/{job_id}/events` для каждого отправленного джоба, тосты о завершении/ошибке, инвалидация кеша превью и обновление счётчика активных задач в топбаре.
5. Область превью: фильтры All/Video/Image/Audio/World, воспроизведение медиа по `/api/media/{id}/file`, миниатюры `/api/media/{id}/thumbnail`, лента последних 24 элементов из одного запроса к `/api/media` (`limit=24`), постер и ссылка в штатную галерею Worlds для `.wgpworld` без `<iframe>`.

**Проверка Этапа 2:**
- Vitest: все тесты параметров и валидации медиа зелёные (включая отклонение `> 512 MiB` и `.gif` как изображения).
- Pytest: `test_jobs_sse.py` проходит, новый тест подтверждает наличие `native_settings` и `resolution_choices` в ответе модели.
- Ручной/E2E прогон: выбрать модель (например, `qwen_image_21_turbo_7B`), изменить параметр (виден бейдж `Modified`), сменить модель и вернуться — неизвестные/неподдерживаемые ключи не удалены (есть бейджи `Not supported`), сброс сбрасывает только известные значения. Отправка задачи через Run создаёт задачу на `/api/jobs`, живой статус приходит по SSE, после `complete` в области превью появляется результат без перезагрузки страницы.

### Этап 3 — Модуль позы и камеры (Вариант 1)

**Задачи:**
1. **Подэтап 3.0 — аудит моделей и `pose_targets` на бэкенде:**
   - Проверить по коду `models/wan/` и других семейств условия чтения `image_guide`/`video_guide` с готовой картой (`skip_video_guide_preprocess`, `video_guide_processes`, обработка `P`/`D` в пайплайне).
   - Написать `plugins/wan2gp_studio/pose_targets.py` (функция `pose_targets_for_model(model_def) -> list[...]` с правилами и текстом пояснения) и подключить поле `pose_targets` в `GET /api/models/{model_type}`. Написать pytest на модели с `skip_video_guide_preprocess=True`, со строкой букв и без флага.
   - Проверить в коде точный формат значения `image_refs` (список или строка) и буквы `image_prompt_type`/`video_prompt_type` для режимов Start/Ref/Control.
2. Собрать `rig.ts` (иерархия суставов, ось вращения и лимиты углов, пресеты поз «стойка», «сидя», «шаг», «поднятая рука» и т.д., сброс позы), чистые тесты Vitest на границы углов.
3. `PoseCameraModal.tsx` на Three.js / R3F: манекен капсулами/сферами, камера `position`/`target`/`fov` + OrbitControls, панель пресетов ракурсов, выбор вида карты (`shaded` цветной манекен / `pose` скелет / `depth` / `silhouette`), селектор режима применения (только разрешённые для текущей модели из `pose_targets` и capability-флагов), размер карты из текущего `settings.resolution`.
4. `renderMaps.ts` с рендер-таргетом (`samples: 4`), синхронным чтением пикселей, переворотом строк и экспортом PNG Blob. Без `preserveDrawingBuffer`.
5. `usePoseUpload.ts`: загрузка через `POST /api/media/upload`, извлечение `item.path` и `item.id`, запись пути в нужный ключ вложения и записи `studio_pose_camera` в `settings` (или в `params.poseCamera` для медиа/генерационного узла Workflow, когда модалка открыта оттуда), обновление слота и превью миниатюры по `mediaId`.
6. Проверка освобождения WebGL при закрытии модалки (unmount, dispose геометрий/материалов/рендер-таргетов).

**Проверка Этапа 3:**
- Vitest на `rig.ts` (лимиты углов суставов, сериализация/восстановление состояния) и функции нормализации размера рендера.
- E2E (`test_spa_pose_camera.py` с моком ответа `POST /api/media/upload` на уровне Playwright route или реальной загрузкой в тестовый output root): открытие модалки, смена позы и ракурса, рендер PNG (Blob размером > 0, декодированный `Image` имеет ожидаемые `width`/`height`), попадание строкового пути `item.path` в `image_guide`/`image_start` и объекта `studio_pose_camera` в JSON `settings`, закрытие и повторное открытие — поза и камера восстановлены. Отправленный в очередь джоб после завершения повторяется через Repeat с тем же `studio_pose_camera` в сохранённых `settings` (проверяется через API `/api/jobs/{id}`).
- При закрытии модалки `document.querySelector('canvas')` внутри модалки исчезает, контекст WebGL освобождён (проверка диагностических счётчиков геометрий/текстур при 10 циклах open/close — значения не растут).

### Этап 4 — Queue и Media Center

**Задачи:**
1. `QueueView`: вызов `/api/tasks` через TanStack Query с опросом 5 с по правилу видимости, фильтры, карточки с миниатюрами из поля `media`, фазой и процентом, прогресс-барами, кнопками Cancel и Repeat (с правильным разделением маршрутов по `kind` и `engine` — на Этапе 4 пока генерационные `/api/jobs/...` и существующие workflow `/api/tasks/...`, позже добавляется ветка `/api/graph/runs/...` на Этапе 5), счётчик активных задач в навигации синхронизирован с общим стором.
2. `MediaCenterView`: сетка `PAGE = 200`, оконный кеш страниц с жёстким потолком в памяти (не более 3 страниц = 600 карточек, скелетоны при подгрузке, дозапрос вытесненных страниц при скролле назад), мультивыбор ≤ 1000 id, фильтры типов (`kind`) и сортировка, поиск по строке.
3. Лайтбокс: большое превью/плеер `/api/media/{id}/file`, миниатюры/метаданные `/api/media/{id}`, кнопки SendTo (с выбором цели из `/api/sendto/targets` и переходом по ссылке `/?studio_sendto=<id>` в основной WanGP UI — в существующий Gradio-мост SendTo на ядре это работает без доработок!), действия «В Generate» (подставить путь файла в соответствующий слот настроек Generate и перейти на `#/generate`) и «В Workflow» (на этапе 4 сохраняет в сторе отложенное вложение, на этапе 5 узел появляется на канвасе).
4. `UploadCenter`: очередь локальных файлов, предпроверка типа и лимита `536 870 912` байт до старта, не более 2 одновременных XHR, прогресс по каждому файлу через `upload.onprogress`, кнопки retry/cancel, автообновление галереи по опустошению очереди.
5. `MediaPickerDialog` (выбор из галереи для любого слота медиа в Generate и в будущем инспекторе узла) — использует тот же `mediaRoles.ts`, что и прямая загрузка.
6. Нижний док медиа в оболочке: разворачивается кликом, грузит 1 запрос на 24 последних файла при разворачивании, открывает элемент в лайтбокс, не опрашивает сервер сам по себе.

**Проверка Этапа 4:**
- Vitest на логику окна страниц (размер кеша ≤ 3 страниц при скролле на 50 страниц) и очереди параллелизма загрузок (активных XHR одновременно ≤ 2).
- E2E: прокрутка большой виртуальной галереи (мок или фикстура 2000+ записей) не раздувает DOM (виртуализация/окно DOM-строк тоже ограничено — принято: рендерится только окно видимых карточек + запасные строки, то есть виртуальный скроллер поверх оконного кеша данных, чтобы в DOM было ~20–40 карточек, а не 600); прогресс XHR отображается, отмена загрузки прерывает XHR; отмена активного джоба в Queue меняет его статус на `cancelled` после ответа сервера.

### Этап 5 — Свой движок графов (`graph/`) и редактор на React Flow

Этап разделён на **5A (бэкенд-движок)** и **5B (редактор на React Flow)**. UI графа не начинаем вплотную к сырому API: сначала бэкенд проходит свои тесты на фейковой сессии.

**Этап 5A — Python-движок в `plugins/wan2gp_studio/graph/`:**
1. `ir.py`: константа `SCHEMA = "wan2gp-studio-graph"`, наборы типов узлов MVP (§6.3), `node_ports` с учётом `model_def`, `normalize_graph` (приведение `position`, `params`, `enabled`, `id`, ребёр в формат `source.node`/`source.port`), `validate_graph` (типы портов, существование портов, циклы, наличие `model_type` у генерационных узлов), `topological_order`. Поддержка конвертера legacy-графов форка в наш IR.
2. `store.py`: `GraphStore` и `BlockStore` в `<workspaces>/studio/graphs|blocks/` с атомарной записью и защитой от path traversal.
3. `comfy.py`: импорт и экспорт ComfyUI (оба варианта JSON — API prompt dict и UI workflow с `nodes`/`links`). Часть логики сопоставления уже написана в Studio `workflow_compat.py` (`_import_comfyui`, `_import_comfyui_ui`, `_export_comfyui_ui` — можно адаптировать наши собственные функции Studio к нашему IR без импорта модулей форка; там, где они дёргают `self._module("graph_model")` форка, логику переводим на `ir.py`).
4. `nodes.py` и `executor.py`: сборка `task_settings`, маппинг входов портов в `ATTACHMENT_KEYS`, `config`-узлы, подстановка переменных в текст, санация числовых параметров, исполнение через публичные методы `WanGPSession` (`submit_task`, `submit_media_postprocessing`, `submit_audio_remux`, `submit_audio_postprocessing`) с отзывчивой отменой (`job.done`, `job.cancel()`, sleep 0.1 с) и монотонным общим прогрессом.
5. `runner.py`: менеджер запусков с потоками, `RLock`, `MAX_ACTIVE_RUNS = 3`, буфером событий 400, `generation_started`, сериализацией релиза VRAM под `self._lock` (через `plugin.release_model()` и unload-флаги графа), `partial=True` при отмене с частичными результатами, сайдкарами только внутри `output_root` (`<workspaces>/studio/graph_outputs/`), персистентностью в `studio_runs.json` с полем `engine: "studio-native"` и колбэком завершения в общий `/api/tasks`.
6. Подключение всех маршрутов `/api/graph/*` из таблицы §6.8 в `plugin.py`, плюс точечная диспетчеризация в `POST /api/tasks/{task_id}/repeat` (если у записи `engine == "studio-native"` → запуск через новый раннер, иначе старый путь — старые тесты продолжают проходить). Добавить `graph_outputs` в `_media_roots()` и инициализацию подпапки `graphs`/`blocks` через `_studio_state_dir()`.
7. Тесты pytest:
   - `test_graph_ir.py` (топологический порядок, цикл с ошибкой, порты, нормализация legacy, slug/path traversal в `store.py`);
   - `test_graph_native_settings.py` (на реальных `model_def` из `defaults/` без форка — ключевой тест, что схема параметров доступна без `wan2gp-wanflow-ui`);
   - `test_graph_executor.py` (фейковая `session` с быстрыми `SessionJob`-заглушками: порядок передачи результата узла А в `image_start` узла Б, скип disabled-узла, отмена на середине с `cancelled` и `partial=True`, релиз VRAM после fail/cancel с `generation_started`, отсутствие релиза пока бежит соседний активный запуск, сохранение настроек `poseCamera` в графе, но отсутствие его в `task_settings`);
   - `test_graph_api.py` (FastAPI TestClient на маршрутах `/api/graph/*` при полностью отсутствующем/выключенном `wan2gp-wanflow-ui` в фейковом реестре плагинов: CRUD, validate, runs, SSE, cancel, repeat; проверка, что `/api/workflow/status` при этом по-прежнему честно отдаёт 200 со своим старым `state` для legacy UI).

**Этап 5B — Редактор на React Flow в SPA:**
1. `graphs.ts` клиент API `/api/graph/*` + адаптер конвертации нашего IR ↔ формат `nodes`/`edges` React Flow (`Handle id` совпадает с именем порта IR — сохранять явный `sourceHandle`/`targetHandle` при конвертации, чтобы порты не путались при нескольких входах одного типа).
2. Кастомные узлы для всех типов v1 с типизированными портами и цветовой/текстовой индикацией, бейджами статусов исполнения (`queued`/`running`/`done`/`error`/`cancelled`/`skipped`) и прогрессом прямо в шапке узла.
3. Панель добавления узлов (каталог типов с поиском, шаблоны графов), библиотека сохранённых графов (список, открыть, создать, дублировать, удалить), панель блоков (сохранить выделенный подграф как блок, вставить блок).
4. Инспектор выбранного узла (`GraphInspector.tsx`): рендерится через нашу же `ParameterForm`! Порты, соединённые входящим ребром, получают в `ParameterForm` признак `inherited: true` (контрол `disabled`, бейдж «From node», Reset скрыт). Кнопка `Pose & Camera` у медиа/генерационных узлов открывает модалку Этапа 3 с записью результата в `params` узла и `params.poseCamera`.
5. Валидация: клиентская (`validation.ts` в Vitest — быстрый запрет самосвязей и циклов прямо в `isValidConnection` React Flow при попытке нарисовать ребро) + серверная (`POST /api/graph/validate` перед запуском и по кнопке Validate, вывод списка ошибок с переходом к проблемному узлу).
6. Импорт/экспорт JSON: файл `.json` → `POST /api/graph/import` → загрузка результата на канвас с показом отчёта импорта (сколько узлов перенесено, список `unsupported_nodes`, если есть); скачивание через `/api/graph/workflows/{slug}/export?format=studio` и `format=comfyui` или экспорт текущего несохранённого канваса.
7. Запуск графа (`POST /api/graph/runs`), подписка `useRunStream` на SSE `/api/graph/runs/{id}/events` (на `end` закрытие `EventSource`, обновление узлов только по `node_id` в Zustand, сохранение позиции камеры React Flow при обновлении статусов узлов), кнопка Cancel, панель итоговых файлов и частичных результатов (`partial`), кнопка Repeat из текущего запуска и из Queue.
8. Результаты узлов графа доступны для передачи в следующий узел (медиа-порты несут пути, выводятся на узле миниатюрой через поиск в Media Index по пути или компактной подписью файла — в MVP отображаем имя файла и ссылку открытия через `/api/media/...` если файл попал в индекс, иначе только имя).

**Проверка Этапа 5:**
- Все новые и старые pytest зелёные, включая прохождение новых тестов графа **при отключённом плагине `wan2gp-wanflow-ui`** (можно временно переименовать/скрыть плагин в тестовом `STUDIO_PLUGINS_ROOT` или проверить через фейковый реестр `plugin_manager` — тест в коде делает это чисто без перемещения папки на диске).
- Vitest на конвертацию IR↔React Flow (круговой прогон без потери `sourceHandle`/`targetHandle` и `params.poseCamera`) и `isValidConnection` (циклы запрещены).
- E2E на React Flow: сборка графа «текст/промпт → `generate_image` (или пресет модели)», запуск через `POST /api/graph/runs` (в E2E без GPU можно подменять маршрут сети через Playwright `route` на детерминированный фейковый сценарий SSE + ответов API, либо прогон на реальном бэкенде с тестовой моделью для smoke), подсветка активного узла по SSE, рендер бейджа `From node` у связанного параметра, отмена и Repeat из истории.

### Этап 6 — Models, Dashboard, Resources, Plugins, Settings

**Задачи:**
1. `ModelsView` (TanStack Query, кеш каталога `staleTime: 30s`, инвалидация по кнопке Refresh): фильтры и поиск, карточка/панель деталей модели с доступностью локальных файлов (`metadata` из ответа модели), список пресетов и инвентарь LoRA (`loras` ответа), кнопки «Открыть в Generate» (загружает модель/пресет в стор Generate и переходит на `#/generate`) и «Использовать в Workflow» (создаёт узел генерации под эту модель на пустом или текущем канвасе и переходит на `#/workflow`). Никаких деструктивных операций с файлами моделей (оставлено Models Manager).
2. `DashboardView`: сводка по количеству моделей по типам вывода, статусу runtime, активным задачам и последним файлам. `refetchInterval` 5000 с `enabled` только на активном экране и видимой вкладке.
3. `ResourcesView` и `SystemPopover` на топбаре: карточки CPU, RAM, VRAM, загрузка GPU, температура (если NVML доступен, иначе честный бейдж «unavailable»), простые SVG-графики истории последних 60 точек (без сторонней chart-библиотеки). Опрос раз в 2 с только на активном экране или при открытом попапе. Чип GPU в топбаре — раз в 15 с при видимой вкладке, индикатор цветом и текстом процентов.
4. `PluginsView` (здоровье плагинов): таблица с бейджами всех состояний из `plugin_health.py` (`current`, `behind`, `fork`, `fork-diverged`, `stale-refs`, `upstream-gone`, `fork-detached` и др.), колонка совместимости `wangp_compatible`, кнопка «Проверить обновления» (`POST /api/plugins/health/refresh`), индикатор «сканирование идёт в фоне» с ограниченным опросом результата (до 30 с, потом сообщение «результат появится позже, обновите вручную»). Никакого автообновления кода.
5. `SettingsView`: реестр `/api/environment` (уровни интеграций L1/L2, лицензии, capability-пилюли, состояния enabled/disabled/not_installed), версия ядра и версия плагина, информация о базовом URL API, кнопки «Открыть классическую Studio (`/studio/`)» и «Открыть WanGP UI (`/`)», ссылки на лицензии.

**Проверка Этапа 6:**
- Playwright с перехватом запросов: при открытии Resources счётчик запросов `/api/telemetry` растёт примерно раз в 2 с; после перехода на Models запросы телеметрии прекращаются (через 2.5 с новых запросов нет, кроме чипа GPU с его 15-секундным периодом). При установке странице `visibilityState = 'hidden'` (через CDP/эмуляцию или проверку логики в unit-тесте хелпера `useVisibleInterval`) опросы не выполняются.

### Этап 7 — Cutover, LAN-приёмка и полный контур тестов

**Задачи:**
1. **Переключение точки входа `/studio/`:**
   - После подтверждения паритета на `/studio/next/` корень `/` Studio-подприложения начинает отдавать собранный SPA (`web/spa/index.html` с meta API base `/studio/api/`).
   - Старый UI до его окончательного удаления остаётся доступен по адресу `/studio/legacy/` (`index()` на legacy-путь и mount `/legacy/assets` — согласование URL ассетов: текущие JS/CSS старого UI ходят на относительные `assets/...` и `api/...`. При раздаче старого `index.html` по `/studio/legacy/` его `fetch("api/...")` уйдёт в `/studio/legacy/api/...` и сломается! Поэтому если сохраняем legacy — правильный способ: на время переходного периода держать legacy на корне `/studio/`, а новый SPA на `/studio/next/`, и **переключить** их местами только после того, как старый UI решено вывести из эксплуатации, а не параллельно двумя URL. Альтернатива без поломки: вставлять в legacy `index.html` тег `<base href="/studio/">` при отдаче по `/studio/legacy/` — тогда и `assets/...`, и `api/...` старого UI продолжают указывать на корень `/studio/`! Примем этот надёжный вариант с `<base href>` для legacy после cutover.)
   - Обновить плашку версии плагина: решение о финальной версии (например, `2.0.0` для SPA-эпохи — отдельный вопрос пользователю при cutover; в плане указываем, что версия синхронизируется в `plugin_info.json`, `plugin.py` и UI топбара).
   - Удаление зависимости от `wan2gp-wanflow-ui` и старых файлов `web/assets/*` / `web/index.html` производится отдельным коммитом только после приёмки пользователем нового UI (до этого момента ничего не удаляем).
2. **Проверка LAN:**
   - Запуск `env_uv/Scripts/python.exe wgp.py --listen --server-port <port>` (auth по умолчанию выключена).
   - Доступ с другого физического устройства в той же LAN (телефон/ноутбук по `http://<LAN-IP>:<port>/studio/`): проверка открытия SPA, разделов, загрузки превью и миниатюр, отправки задачи в очередь и получения SSE прогресса (фаервол Windows на порт — проверить, что правило пропускает подключения на частной сети).
3. **Реконнект SSE по `Last-Event-ID` и `?cursor=`:**
   - Python-тест SSE с обрывом соединения после чтения первых N событий и повторным запросом с `Last-Event-ID` → сервер отдаёт только события строго после курсора и `event: end` ровно один раз.
   - E2E/Playwright тест на ручной перезапуск стрима клиентским `sse.ts` с `?cursor=` — нет дублей событий, поток корректно завершается на `end`.
4. **Полный регрессионный прогон:**
   - Все тесты плагина: `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests -q` (старые 150 + новые тесты движка графов и эндпоинтов).
   - Дополнительные штатные сьюты репо по `AGENTS.md`: `plugins/wan2gp-civitai-library/tests`, `plugins/wan2gp-krea2-identity-edit/tests` (не задеты, но прогон дёшев и контролирует общее дерево).
   - Vitest полный (`npm test -- --run`) + `npm run typecheck`.
   - Playwright E2E на новый SPA (`test_spa_*.py`): генерация, рендер/загрузка карты позы, граф (запуск, статус, отмена), брейкпоинт `< 1025px` (инспектор и канвас сохраняют рабочий вид, кнопка Run доступна без горизонтального скролла), реконнект SSE.
   - GPU-приёмка на реальной машине: `env_uv/Scripts/python.exe scripts/gpu_acceptance.py` (реальная генерация, отмена на денойзе, unload VRAM после отмены, переключение моделей) — обязательна перед удалением старого фронтенда и форка из плагина.

---

## 10. Открытые детали, которые закрываются на конкретных этапах (не требуют решения сейчас)

1. **Точное имя типа текстового узла в старых графах форка** — проверяется по `plugins/wan2gp-wanflow-ui/examples/` и шаблонам перед написанием `ir.py` в подэтапе 5A (поддержим оба алиаса при импорте).
2. **Формат `image_refs` (список путей vs строка)** — перед реализацией слотов Этапа 2 сверяется с `web/assets/generate.js` и `shared/api.py` (единый helper `formatAttachmentValue` в клиенте).
3. **Список пар `(модель, режим)` для прямой карты контроля `image_guide`** — формируется по факту аудита кода моделей в подэтапе 3.0, без заранее выдуманных обещаний поддержки всех моделей.
4. **Номер новой версии при cutover** (`2.0.0` против `1.7.0`) — фиксируется на Этапе 7 с синхронизацией `plugin_info.json` и UI.

---

## 11. Бюджеты памяти браузера и защита от утечек (нормативные правила)

Ориентиры памяти вкладки (норма для приёмки на Этапе 7):

| Сценарий | Ориентир RAM вкладки | Дополнительно VRAM |
|---|---:|---:|
| Холодный старт (Generate) | ~120–180 МБ | 0 |
| Workflow (20–50 узлов, React Flow в одном окне) | ~140–220 МБ | 0 |
| Открытая модалка 3D Pose & Camera | +80–200 МБ | +50–150 МБ (MSAA render targets и WebGL-буферы) |
| Media Center (1000+ файлов) | Рост кучи ограничен окном данных и виртуальным DOM (без линейного роста от числа пролистанных страниц) | 0 |

Обязательные правила реализации (проверяются код-ревью и тестами):

1. **3D-вьюпорт (`PoseCameraModal`)**:
   - `<Canvas>` рендерится только при открытой модалке (условный mount/unmount; никакого скрытия через `display: none` с живым контекстом); `frameloop="demand"`.
   - При размонтировании вызываются `.dispose()` на всех `WebGLRenderTarget`, геометриях, материалах и текстурах, а затем `renderer.dispose()` и `renderer.forceContextLoss()` для немедленного освобождения контекста на машине, где может идти генерация.
   - При экспорте карты через `readRenderTargetPixels` используется **один переиспользуемый типизированный буфер** (`Uint8Array`) и переиспользуемый вспомогательный `<canvas>`/`ImageData` — после каждого экспорта буферы не плодятся заново. Ссылки на временные `Blob`/`ObjectURL` обнуляются после завершения загрузки.
2. **React Flow и `ParameterForm` в Workflow**:
   - Узлы и рёбра хранятся в Zustand с точечными селекторами (компонент узла подписан только на свой `node.id` и свой `data.status`/нужные поля через `useStore(state => ...)` со `shallow`-равенством, где применимо).
   - Внутри самого узла на канвасе **не рендерится форма параметров** (никаких `ParameterForm` внутри React Flow ноды). Полная форма параметров живёт только в **одном боковом инспекторе** для единственного выбранного узла. Узел на канвасе показывает только заголовок, модель, 1–2 ключевых параметра и статус/прогресс.
3. **TanStack Query и кеш списков**:
   - Дефолт `QueryClient` (уже настроено в Stage 1 `providers.tsx`): `gcTime: 60_000` (60 с вместо 5 минут), `refetchOnWindowFocus: false`, `refetchIntervalInBackground: false`.
   - Для `/api/media` и больших постраничных списков задаётся короткий `gcTime` (30–60 с) и действует собственный оконный кеш страниц (`PAGE = 200`, удержание не более 3 страниц в сторе/картах + виртуализация DOM — не более ~30–40 DOM-карточек одновременно), а не безграничный массив страниц в бесконечном кеше Query.
4. **`ObjectURL`**:
   - Каждый `URL.createObjectURL(blob)` сопровождается `URL.revokeObjectURL(url)` сразу после загрузки (в `finally` промиса загрузки) или в cleanup при замене превью/размонтировании `<img>` (`useEffect` cleanup). Запрещается хранить коллекцию неотозванных blob-URL в сторе. Для готовых результатов предпочитается потоковый путь сервера `/api/media/{id}/file`, а не `ObjectURL` в памяти.
