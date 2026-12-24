<!-- readme:header-start -->
<!-- ha-marketplace:exclude-start -->
<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=03a9f4&height=200&section=header&text=Tado%20Auto-Assist&fontSize=44&fontColor=ffffff&fontAlignY=40&desc=Native%20Home%20Assistant%20integration%20replacing%20the%20Tado%20Auto-Assist%20add-on%20%28geofencing%20%26%20o...&descAlignY=68&descSize=18" alt="Tado Auto-Assist Banner" width="100%">
</p>
<!-- ha-marketplace:exclude-end -->

# Tado Auto-Assist

<!-- ha-marketplace:exclude-start -->
[![CI](https://github.com/FaserF/ha-tado_aa/actions/workflows/ci.yml/badge.svg)](https://github.com/FaserF/ha-tado_aa/actions/workflows/ci.yml)
[![Downloads (Current release)](https://img.shields.io/github/downloads/FaserF/ha-tado_aa/latest/tado_aa.zip?label=Downloads%20(Current%20release)&style=flat-square)](https://github.com/FaserF/ha-tado_aa/releases)
[![GitHub Release](https://img.shields.io/github/v/release/FaserF/ha-tado_aa?style=flat-square)](https://github.com/FaserF/ha-tado_aa/releases)
[![License](https://img.shields.io/github/license/FaserF/ha-tado_aa.svg?style=flat-square)](LICENSE)
[![Home Assistant Marketplace (fka HACS)](https://img.shields.io/badge/HA-Marketplace-blue.svg?style=flat-square)](https://my.home-assistant.io/redirect/marketplace_repository/?repository=FaserF/ha-tado_aa&category=integration)
[![Add to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tado_aa)
[![Documentation](https://img.shields.io/badge/docs-Astro_Starlight-blue.svg?style=flat-square)](https://faserf.github.io/ha-tado_aa/)
<!-- ha-marketplace:exclude-end -->

Native Home Assistant integration replacing the Tado Auto-Assist add-on (geofencing & open-window detection).

## 🧭 Quick Links

| | | | |
| :--- | :--- | :--- | :--- |
| [📖 Docs](https://faserf.github.io/ha-tado_aa/) | [✨ Features](#-features) | [📦 Installation](#-installation) | [🐛 Issues](https://github.com/FaserF/ha-tado_aa/issues) |
| [🏠 All HA Projects](https://fabiseitz.de/ha) | [🤝 Contributing](#-contributing) | [❤️ Support](#-support-this-project) | [📄 License](#-license) |
<!-- readme:header-end -->

<!-- readme:docs-start -->
## 📖 Website, Live Demo & Documentation

> Explore the website & interactive documentation at **[https://faserf.github.io/ha-tado_aa/](https://faserf.github.io/ha-tado_aa/)** — featuring full-text search, dark/light mode, configuration guides, and FAQ.

[🛡️ Security](https://faserf.github.io/ha-tado_aa/security/)
<!-- readme:docs-end -->

<!-- readme:auto-start -->

## 🏗️ Architecture Overview

Native Home Assistant integration replacing the Tado Auto-Assist add-on (geofencing & open-window detection). (`v0.1.0`)

- **Type:** `ha-integration`
- **Repository:** `https://github.com/FaserF/ha-tado_aa`
- **HA Domain:** `tado_aa` (`cloud_polling`)

## 📋 Prerequisites

- Home Assistant `2026.12.0+`
- HACS / Home Assistant Marketplace (recommended) or manual copy

## 🚀 Quickstart

1. Install via **Home Assistant Marketplace (fka HACS)** or copy `custom_components/tado_aa` into your HA `/config/custom_components/`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration** and select **Tado Auto-Assist**.

## ⚙️ Configuration

| Key | Scope | Type | Description |
| :--- | :--- | :--- | :--- |
| `username` | `config:user` | `string/auto` | Tado Email / Username |
| `password` | `config:user` | `string/auto` | Tado Password |
| `min_temp` | `config:user, options:init` | `string/auto` | Minimum Temperature (°C) |
| `max_temp` | `config:user, options:init` | `string/auto` | Maximum Temperature (°C) |
| `enable_temp_limit` | `config:user, options:init` | `string/auto` | Enforce min/max temperature limits |
| `check_interval` | `config:user, options:init` | `string/auto` | Check interval (seconds) |
| `auto_assist_enabled` | `config:user, options:init` | `string/auto` | Enable Auto-Assist (geofencing & open window) |
| `privacy_accepted` | `config:privacy` | `string/auto` | I understand and accept this data processing |
| `sentinel_issues_opt_in` | `config:privacy` | `string/auto` | Optional: Share redacted error & diagnostic reports via HA Sentinel |
| `sentinel_analytics_opt_in` | `config:privacy` | `string/auto` | Optional: Share anonymous usage counters via HA Sentinel |

## 🔗 Automatic FaserF Ecosystem Connectors

| Connector | Protocol | Integration |
| :--- | :--- | :--- |
| **Home Assistant Supervisor / Core** | `native` | Standardized `faserf-ha-templates` / `faserf-addon-sdk` lifecycle & repairs |

## 🛠️ Troubleshooting

- `cannot_connect`: Failed to connect. Please check host, network, or service availability.
- `invalid_auth`: Invalid authentication credentials.
- `invalid_url`: Invalid URL format.
- `mfa_pending`: Verification not completed yet. Please approve the login link first.
- `no_results`: No matching results found. Please adjust your search.
- `privacy_required`: Please confirm the data processing notice to continue.
- `timeout`: Connection timed out. Please try again.
- `unknown`: Unexpected error occurred.

<!-- readme:auto-end -->

<!-- readme:install-start -->
<!-- ha-marketplace:exclude-start -->
## 📦 Installation

### Home Assistant Marketplace (fka HACS) (Recommended)

1. Open **Home Assistant Marketplace** (or **HACS**) in Home Assistant.
2. Search for **ha-tado_aa** (or add `https://github.com/FaserF/ha-tado_aa` as a custom repository).
3. Download the integration and restart Home Assistant.
4. Add the integration via **Settings → Devices & Services → Add Integration** (`tado_aa`).

> 💡 **Browse all FaserF Home Assistant integrations & add-ons:** [https://fabiseitz.de/ha](https://fabiseitz.de/ha)

<!-- ha-marketplace:exclude-end -->
<!-- readme:install-end -->

<!-- readme:support-start -->
## ❤️ Support This Project

> I maintain this project in my **free time** — bug hunting, new features, and testing on real hardware. Every donation helps keep open-source projects independent and 100% free.

<div align="center">

[![GitHub Sponsors](https://img.shields.io/badge/Sponsor%20on-GitHub-%23EA4AAA?style=for-the-badge&logo=github-sponsors&logoColor=white)](https://github.com/sponsors/FaserF)&nbsp;&nbsp;
[![PayPal](https://img.shields.io/badge/Donate%20via-PayPal-%2300457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/FaserF)

</div>

More sponsorship options: [https://github.com/sponsors/FaserF](https://github.com/sponsors/FaserF)
<!-- readme:support-end -->

<!-- readme:footer-start -->
## 🤖 Autonomous Agent Commands

Interact with `faserf-hermes-agent[bot]` in issues and pull requests:

- `@faserf-hermes-agent review` — Request an on-demand automated code review.
- `@faserf-hermes-agent resolve` — Request autonomous investigation and bugfix PR generation.
- `@faserf-hermes-agent help` — Display supported commands and capabilities.

## 🤝 Contributing

Contributions, issues, and feature requests are welcome via the [issues page](https://github.com/FaserF/ha-tado_aa/issues).

## 📄 License

Distributed under the [MIT License](LICENSE).
<!-- readme:footer-end -->
