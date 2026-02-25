# Project Sentinel

![Version](https://img.shields.io/badge/Version-2.1.0-brightgreen?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Active-success?style=for-the-badge)
![Security](https://img.shields.io/badge/Security-Economic%20Security-blue?style=for-the-badge)
![Stack](https://img.shields.io/badge/Tech-Python%20%7C%20SQLite%20%7C%20LLM-green?style=for-the-badge&logo=python)
![Focus](https://img.shields.io/badge/Focus-HBM%20Supply%20Chain-red?style=for-the-badge)

**AI-Augmented HBM Supply Chain Monitor & Strategic Early Warning System**

OSINT-driven supply chain risk assessment for semiconductor chokepoints, powered by AI Swarm LLM analysis and dataclaw-based data sanitization.

## The Silicon Kill-Chain

```mermaid
graph LR
    subgraph Korea["South Korea (Chokepoint)"]
        SK[SK Hynix] --> HBM[HBM3E Production]
        SAM[Samsung] --> HBM
    end

    subgraph Routes["Distribution Routes"]
        HBM --> LEGAL[Legal Export]
        HBM --> DIVERT[Diversion Risk]
    end

    subgraph EndUsers["End Users"]
        LEGAL --> US[US Data Centers]
        LEGAL --> TW[TSMC Integration]
        DIVERT --> PROXY[Shell Companies]
        PROXY --> CN[Restricted Entities]
    end

    subgraph Detection["Project Sentinel"]
        OSINT[OSINT Collector] --> SANITIZE[Dataclaw Sanitizer]
        SANITIZE --> ANALYZE[AI Risk Pipeline]
        ANALYZE --> ALERT[Early Warning]
        ALERT --> HF[HuggingFace Dataset]
    end

    DIVERT -.->|monitors| OSINT
```

## Features

- **OSINT Signal Collection**: Automated scraping from Google News RSS, think tank feeds, government sources
- **AI-Powered Analysis**: LLM-driven signal analysis via AI Swarm (Gemini, DeepSeek, Qwen, etc.)
- **PII/Secret Sanitization**: Powered by [dataclaw](https://github.com/Swn94/dataclaw) — redacts API keys, tokens, emails, IPs
- **HuggingFace Export**: Publish collected signals as structured datasets
- **Risk Scoring**: Composite assessment across kinetic, economic, and policy dimensions
- **Export Control Detection**: Identify potential sanctions evasion patterns
- **Multi-hop Route Analysis**: Recursive CTE queries for circular trade detection

## Architecture

```
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│  OSINT Collector  │───▶│   Sanitizer      │───▶│  Risk Pipeline   │
│  (collector.py)   │    │  (sanitizer.py)  │    │  (sentinel.py)   │
│  RSS + Web Scrape │    │  dataclaw PII    │    │  SQLite + scoring│
└──────────────────┘    └──────────────────┘    └──────────────────┘
                                                         │
                              ┌───────────────────────────┤
                              ▼                           ▼
                     ┌──────────────────┐    ┌──────────────────┐
                     │   AI Analyzer    │    │    Exporter       │
                     │  (analyzer.py)   │    │  (exporter.py)    │
                     │  LLM Swarm API   │    │  HuggingFace Hub  │
                     └──────────────────┘    └──────────────────┘
```

## Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/Swn94/Project-Sentinel.git
cd Project-Sentinel
pip install -r requirements.txt

# Optional: install dataclaw for PII sanitization
pip install git+https://github.com/Swn94/dataclaw.git
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your LLM endpoint and API key
```

Key environment variables:
| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_BASE_URL` | `http://localhost:8100/v1` | LLM API endpoint |
| `LLM_API_KEY` | `sk-elice-litellm-key` | LLM API key |
| `LLM_MODEL` | `swarm/gemini-flash` | Model to use |
| `HF_TOKEN` | — | HuggingFace token for dataset export |

### 3. Run

```bash
# Collect OSINT signals
sentinel collect

# Run risk assessment (without AI)
sentinel run

# Run with AI analysis
sentinel run --ai

# Sanitize collected signals (redact secrets/PII)
sentinel sanitize

# Export as dataset
sentinel export -o data/export.jsonl

# Export to HuggingFace
sentinel export --hf-repo username/sentinel-data

# Check system status
sentinel status
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `sentinel run [--ai]` | Full risk assessment pipeline |
| `sentinel collect` | Collect OSINT signals from feeds |
| `sentinel sanitize` | Redact secrets/PII from signals |
| `sentinel export` | Export signals as dataset |
| `sentinel status` | Show database status |

## GPU Deployment (Elice Cloud)

```bash
# Set up environment
source ~/gpu-env.sh
export PYTHONPATH=/path/to/Project-Sentinel:/path/to/dataclaw

# Run with local LiteLLM
LLM_BASE_URL=http://localhost:8000/v1 sentinel run --ai
```

## Database Schema

- **supply_chain_node**: Entities in supply chain (IP holders, chokepoints, proxies, end-users)
- **supply_chain_edge**: Relationships between nodes
- **sanctioned_entity**: Known restricted entities
- **osint_signal**: Structured intelligence from OSINT sources
- **risk_assessment**: Computed risk scores with evidence chains

## Data Sources

| Source | Type | Status |
|--------|------|--------|
| Google News RSS (HBM/semiconductor) | RSS | Working |
| CSIS | RSS | 403 from some IPs |
| BIS.gov | Web | SSL issues |
| SIA (semiconductors.org) | Web | Working |

## Dataset

Published signals are available on HuggingFace:
**[hugefiasco94/sentinel-osint-data](https://huggingface.co/datasets/hugefiasco94/sentinel-osint-data)**

## License

MIT

---

### Disclaimer

This repository is a **research prototype** for AI-augmented export control analysis. It uses open-source data (OSINT) only. No classified military intelligence or proprietary trade secrets were accessed during its development.
