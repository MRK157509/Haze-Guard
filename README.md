# HazeGuard

HazeGuard is a GNSS interference and spoofing monitoring platform. It preserves
the following architecture:

```text
GNSS source or replay publisher -> MQTT/Mosquitto -> FastAPI -> PostgreSQL -> React dashboard
```

The existing software simulator is not a live GNSS receiver. Dataset replay and
simulated detections must remain visibly identified as replay/simulation data.

## Repository layout

- `backend/`: FastAPI application, MQTT consumer, SQLAlchemy models, Alembic migrations, and tests.
- `frontend/`: React, TypeScript, and Vite dashboard.
- `simulator/`: contract-valid software publisher for local demonstrations.
- `infra/mosquitto/`: local Mosquitto listener configuration.
- `docs/`: API, database, MQTT, schema, and simulator documentation.
- `backend/ml/`: dataset preparation and future LSTM inference modules.

## Local prerequisites

- Python 3.11 or newer with `pip`
- Node.js 20 or newer with npm
- Docker with Docker Compose
- PostgreSQL and Mosquitto may be supplied by Docker Compose

## Windows setup

```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
py -m pip install -r backend\\requirements.txt

docker compose up -d mosquitto postgres

$env:HAZEGUARD_DATABASE_URL = 'postgresql+psycopg://hazeguard:hazeguard_dev_pw@localhost:5432/hazeguard'
$env:HAZEGUARD_MQTT_ALLOWED_NODE_IDS = 'sim-node-01,sim-node-02,sim-node-03'
$env:HAZEGUARD_CORS_ORIGINS = 'http://localhost:5173'
# Optional: load a trained LSTM artifact when one exists.
$env:HAZEGUARD_ML_ARTIFACT_DIR = 'C:\path\to\lstm-artifact'

Push-Location backend
alembic upgrade head
uvicorn main:app --reload
Pop-Location
```

In separate terminals:

```powershell
python -m simulator --node-ids sim-node-01,sim-node-02,sim-node-03 --scenario mixed --seed 42
```

```powershell
Push-Location frontend
npm install
npm run dev
Pop-Location
```

The dashboard is available at `http://localhost:5173` by default and the API at
`http://localhost:8000`.

## LSTM training

The training CLI uses session-level train/validation/test partitions and requires
at least three labelled recording sessions:

```powershell
Push-Location backend
python -m ml.train_lstm `
  --dataset-root 'C:\Users\Mandar\Downloads\GNSS Dataset (with Interference and Spoofing) Part III\GNSS Dataset (with Interference and Spoofing) Part III\1221\Processed data' `
  --artifact-dir '..\artifacts\lstm-yunnan-v1' `
  --sessions 21:12 21:17 21:18 `
  --sequence-length 60 `
  --stride 30
Pop-Location
```

Do not interpret a trained run as a calibrated or production-grade detector.
The model confidence scale is 1--10 and the metadata identifies whether it was
calibrated. An unavailable or invalid artifact is reported as `unavailable`;
it never silently becomes a normal/benign result.

## Tests

```powershell
Push-Location backend
python tests/test_api.py
python tests/test_mqtt_validation.py
python tests/test_dataset.py
python tests/test_observation_repository.py
Pop-Location

python -m unittest simulator.tests.test_config simulator.tests.test_generator simulator.tests.test_publisher

Push-Location frontend
npm test
npm run lint
npm run build
Pop-Location
```

PostgreSQL integration tests require an isolated database URL:

```powershell
$env:HAZEGUARD_TEST_DATABASE_URL = 'postgresql+psycopg://...'
```

## Security notes

The checked-in Mosquitto and Compose configuration is for local development:
anonymous MQTT access and fixed development database credentials must not be
reused outside an isolated trusted environment. MQTT authentication/TLS, broker
ACLs, API authentication, and production secrets require explicit deployment
configuration.
