<div align="center">

<img src="docs/logo.png" alt="Bussin' logo" width="140" />

# Bussin'

**Live bus locations, timetables and nearby stops for the UK, in one iOS app.**

<p>
  <img alt="Swift" src="https://img.shields.io/badge/SwiftUI-iOS%2017-FA7343?style=for-the-badge&logo=swift&logoColor=white" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11%E2%80%933.13-1F4762?style=for-the-badge&logo=python&logoColor=white" />
  <img alt="Flask" src="https://img.shields.io/badge/Flask-REST%20API-1F4762?style=for-the-badge&logo=flask&logoColor=white" />
  <img alt="MySQL" src="https://img.shields.io/badge/MySQL-cache-FFC619?style=for-the-badge&logo=mysql&logoColor=black" />
  <img alt="MIT License" src="https://img.shields.io/badge/License-MIT-C3C3C3?style=for-the-badge" />
</p>

<sub>A-Level Computer Science NEA project · 2024–25 · <a href="docs/report/main.pdf"><b>Read the full report (PDF)</b></a></sub>

</div>

<br />

> [!NOTE]
> I built this by hand for my A-Level Computer Science coursework in 2024–25, before AI coding agents were any good at writing code. I was still pretty new to programming back then, so not everything here is best practice. If you're stuck for coursework ideas, I hope this helps! It scored 72/75 (AQA, 2025).

<p align="center">
  <img src="docs/screenshots/02-search-home.jpg" alt="Bussin' home screen: recents, search and buses near you" width="85%" />
</p>

## Highlights

- **Full-stack, built solo:** a SwiftUI iOS app (MVVM) backed by a Flask REST API and MySQL.
- **Integrates six public data sources**, including national bus timetables (TransXChange XML), live GPS feeds (SIRI-VM), stop and locality registers, and bank-holiday and vehicle data.
- **Algorithms implemented from scratch:**
  - a KD-tree for nearest-neighbour search
  - a Helmert transform for converting GPS to British National Grid coordinates
  - a parallel divide-and-conquer prefix sum
- **Matches each live bus to its timetabled service** and reports whether it's early, on time or late.
- **Layered backend:** feature-level orchestrators sit on top of reusable API, parser, database and algorithm modules.
- **Concurrent API calls:** the live-timetable endpoint fetches the timetable and the vehicle positions at the same time.

## What it brings together

Instead of switching between several apps, a rider gets one place for:

- **Their location**, from GPS or a postcode, mapped to the local area and the routes that serve it
- **Every live bus nearby** on a map
- **Today's timetable**, taking weekdays, bank holidays and school terms into account, lined up against their closest stop
- **Where their bus actually is**, and how far it is from schedule
- **Recent routes** and as-you-type route search

## Screenshots

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/01-supply-location.jpg" alt="Supply location" /><br /><sub><b>Share your location</b></sub></td>
    <td align="center"><img src="docs/screenshots/03-timetable-launch.jpg" alt="Closest stop" /><br /><sub><b>Buses near you &amp; closest stop</b></sub></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><img src="docs/screenshots/04-live-timetable.jpg" alt="Live timetable" width="70%" /><br /><sub><b>Live route map &amp; timetable</b></sub></td>
  </tr>
</table>

## Architecture

```mermaid
flowchart LR
    subgraph iOS["iOS app · SwiftUI (MVVM)"]
        V[Views] --> VM[ViewModels] --> M[Models]
    end

    VM -- "HTTP GET · JSON" --> APP

    subgraph BE["Backend · Flask"]
        APP[app.py<br/>REST endpoints] --> S[service<br/><i>orchestrators</i>]
        S --> MS[microservices<br/><i>assemblers</i>]
        S --> AE[api_endpoints]
        MS --> D[determination<br/><i>algorithms</i>]
        MS --> P[parser<br/>XML · CSV · JSON]
        MS --> DB[(database_interactions<br/>MySQL)]
        MS --> U[utils<br/>KD-tree]
        AE --> C[api_client]
    end

    C --> BODS[BODS<br/>timetables & live GPS]
    C --> NAPTAN[NaPTAN / NPTG<br/>stops & localities]
    C --> PC[postcodes.io]
    C --> GOV[GOV.UK<br/>bank holidays]
    C --> DVLA[DVLA<br/>vehicle info]
```

The backend uses an **orchestrator + assembler** design:

- **`service/`**: one *orchestrator* per feature group (user location, bus location, timetable). It routes data between layers.
- **`microservices/`**: *assemblers* that combine the lower layers into single high-level operations, such as "generate today's timetable" or "find my locality".
- **`api_endpoints/`**, **`parser/`**, **`database_interactions/`**, **`utils/`**: feature-independent building blocks. Every outbound call goes through `api_client`, every file goes through the `Parser` interface, and every SQL statement goes through `db_connector`.
- **`determination/`**: pure logic, such as coordinate conversion, operating-day and bank-holiday checks, and the prefix sum.

The design prefers composition to inheritance. Slow-changing datasets (stops, localities, regions, holidays) are cached in MySQL and refreshed on configurable intervals.

## Under the hood

| Algorithm / structure | Where | What it does |
|---|---|---|
| **KD-tree + bounded priority queue** | `utils/LocationKDTree.py` | Finds the locality nearest the user, and the stops nearest a moving bus. The tree is saved to disk and rebuilt when it expires. |
| **Helmert transform + Transverse Mercator** | `determination/Location_Service/Coordinate_Transformer.py` | Converts GPS latitude/longitude to British National Grid easting/northing. |
| **Parallel prefix sum** | `determination/Timetable_Service/Cumulative_Sum.py` | Turns TransXChange run and wait times into arrival times at each stop, using divide-and-conquer with threads. |
| **Holiday-name normalisation** | `determination/Timetable_Service/OperatingDaysChecker.py` | Reconciles the holiday names used in timetable files with GOV.UK's names, stored in a many-to-many relation. |
| **Cluster detection** | `microservices/Timetable_Service/stop_locator_and_timetable_sorter.py` | Groups the stops closest to the user, then labels each service with an offset (`-1, 0, +1…`) relative to now. |
| **Service tagging** | `microservices/Bus_Live_Location_Service/ServiceTagger.py` | Matches each bus's nearest stop pair to every timetabled journey, and resolves conflicts when two buses claim the same service. |

## Getting started

### Prerequisites

- macOS with **Xcode 15+** (iOS 17 SDK)
- **Python 3.11–3.13**. Python 3.14+ isn't supported yet by `mysql-connector-python`.
- **MySQL 8**, e.g. `brew install mysql && brew services start mysql`
- [**XcodeGen**](https://github.com/yonaskolb/XcodeGen): `brew install xcodegen`
- A free [**BODS**](https://data.bus-data.dft.gov.uk/account/signup/) API key. A [**DVLA**](https://developer-portal.driver-vehicle-licensing.api.gov.uk/) key is optional.

### Backend

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # then fill in your API keys and MySQL password
python app.py               # serves on http://127.0.0.1:5000
```

> [!NOTE]
> The first request downloads and caches the national stop, locality and holiday datasets and builds the KD-tree. This takes a few minutes. Later requests use the cache.

> [!TIP]
> On macOS, AirPlay Receiver also uses port 5000. If it's busy, turn it off in *System Settings → General → AirDrop & Handoff*, or change the port in `app.py` and `ios/Bussin/App/APIConfig.swift`.

### iOS app

```bash
cd ios
xcodegen generate           # creates Bussin.xcodeproj from project.yml
open Bussin.xcodeproj
```

Pick an iPhone simulator and press **⌘R**. Optionally, add the Lexend Deca font first (see [`ios/Bussin/Resources/Fonts`](ios/Bussin/Resources/Fonts/README.md)). To run on a physical iPhone, set `APIConfig.baseURL` to your Mac's LAN IP address.

## API reference

All endpoints are `GET` and return JSON.

| Endpoint | Parameters | Returns |
|---|---|---|
| `/location` | `postcode` **or** `latitude`+`longitude` **or** `easting`+`northing` | Locality, region, ATCO area code, coordinates, postcode |
| `/routes` | `atco_code` | Routes in the area, each with its operator |
| `/timetables` | `atco_code`, `route_number`, `noc`, `date_to_search_from_ISO8601`, `latitude`, `longitude` | Closest stops and offset-labelled timetables for each direction |
| `/vehicle_location` | `route_number`, `noc` | Live buses on a route, with DVLA make and colour |
| `/vehicle_location_bounding_box` | `min_lat`, `max_lat`, `min_lon`, `max_lon` | Every live bus inside the box |
| `/live_bus_location_timetable` | `route_number`, `noc`, `atco_code`, `latitude`, `longitude` | Timetable and live buses fetched concurrently, with each bus tagged to its service |

```bash
curl "http://127.0.0.1:5000/location?postcode=AL11UJ"
```

## Project structure

```text
bussin/
├── backend/
│   ├── app.py                   # Flask REST API
│   ├── config.py                # loads .env
│   ├── api_endpoints/           # BODS, NaPTAN, postcodes.io, DVLA clients
│   ├── database_interactions/   # MySQL connector
│   ├── determination/           # coordinate maths, holidays, prefix sum
│   ├── microservices/           # locality lookup, timetable parsing, service tagging
│   ├── parser/                  # parser factory → XML / CSV / JSON
│   ├── service/                 # feature-group orchestrators
│   └── utils/                   # KD-tree, connectivity check
├── ios/
│   ├── project.yml              # XcodeGen spec
│   └── Bussin/
│       ├── App/                 # entry point, API config
│       ├── Features/            # SupplyLocation · SearchBusesHomePage · BusTimetable · LaunchScreen
│       └── Resources/           # asset catalog, fonts
└── docs/
    ├── report/                  # LaTeX source of the project report + compiled main.pdf
    └── screenshots/             # README images
```

The [full report](docs/report/main.pdf) covers the problem investigation, stakeholder analysis, design, testing and evaluation. To rebuild it, run `latexmk -pdf main.tex` inside `docs/report/`.

To test a backend module on its own, run it from inside `backend/`, for example `python -m utils.LocationKDTree`.

## Data sources

[Bus Open Data Service](https://data.bus-data.dft.gov.uk/) ·
[NaPTAN & NPTG](https://naptan.api.dft.gov.uk/) ·
[postcodes.io](https://postcodes.io/) ·
[GOV.UK bank holidays](https://www.gov.uk/bank-holidays.json) ·
[DVLA Vehicle Enquiry Service](https://developer-portal.driver-vehicle-licensing.api.gov.uk/) 

---

<div align="center">
<sub>Built by <b>Chi Lap Tsang</b> · A-Level Computer Science (NEA) · February 2025 · <a href="LICENSE">MIT License</a></sub>
</div>
