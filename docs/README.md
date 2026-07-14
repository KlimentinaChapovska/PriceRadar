# CartPilot 🛒

> AI-powered grocery price comparison platform for Greek supermarkets.

CartPilot lets users compare grocery prices across major Greek supermarket chains, build shopping baskets, calculate potential savings, estimate fuel costs, compare shopping routes, receive price alerts, analyse historical prices, and get AI shopping recommendations.

---

## Quick Start

### 1. Prerequisites

- Python 3.11+
- pip

### 2. Create virtual environment

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
copy .env.example .env   # Windows
cp .env.example .env     # macOS / Linux
# Edit .env and fill in your values
```

### 5. Initialise the database

```bash
python -m cli.main db init
```

### 6. Run the application

```bash
streamlit run app/main.py
```

Open your browser at `http://localhost:8501`.

---

## Supported Supermarkets

| Chain | Display Name |
|---|---|
| `ab_vassilopoulos` | ΑΒ Βασιλόπουλος |
| `sklavenitis` | Σκλαβενίτης |
| `my_market` | My Market |
| `metro` | METRO |
| `lidl` | Lidl |
| `masoutis` | Μασούτης |
| `kritikos` | Κρητικός |

---

## CLI Reference

```bash
# Show all commands
python -m cli.main --help

# Database management
python -m cli.main db init       # Create tables
python -m cli.main db reset -y   # Drop & recreate (DESTRUCTIVE)
python -m cli.main db status     # Check connectivity

# Show current configuration
python -m cli.main config
```

---

## Running Tests

```bash
pytest
# With coverage report
pytest --cov=app --cov-report=html
```

---

## Project Structure

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full folder breakdown.
