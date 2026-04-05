# Focus Group IT Support Simulator

A Python proof-of-concept demonstrating onsite MSP technical support workflows for a hospitality venue environment, as delivered by a Focus Group IT Technical Support Engineer.

## Overview

This project simulates the core daily workflows of an **Onsite IT Technical Support Engineer** serving multiple hospitality venues:

- **Ticket Triage** — Multi-venue ticket prioritisation, SLA tracking, escalation routing, and daily triage reporting
- **Windows & Active Directory Troubleshooting** — Windows Desktop (7/8/10/11) diagnostic engine, AD account management, Group Policy investigation, Exchange/Office 365 issue resolution
- **Network Diagnostics** — DNS, DHCP, TCP/IP, VOIP/QoS, wireless auth (ClearPass), Sonicwall firewall, and HP Aruba switch fault investigation
- **Equipment Deployment Tracking** — Hardware imaging, AD join, configuration lifecycle management for desktops, laptops, printers, and VOIP handsets
- **Daily Operational Checks** — Backup verification, security scan, patch status, network health, AD replication check scheduling and reporting

## Architecture

```
focus-group-it-support-poc/
├── models.py                  # Data models: SupportTicket, ADDiagnostic, NetworkFault, EquipmentDeployment, DailyCheck
├── ticket_triage.py           # Multi-venue ticket prioritisation, SLA tracking, escalation, triage reports
├── windows_ad_troubleshoot.py # Windows Desktop diagnostics, AD/Exchange/Office 365 investigation
├── network_diagnostics.py     # DNS/DHCP/TCP/IP/VOIP/wireless/Sonicwall/HP Aruba fault investigation
├── equipment_deployment.py    # Hardware deployment lifecycle tracker with step-by-step checklists
├── daily_checks.py            # Daily operational check scheduler, action recommendations, health scoring
└── tests/                     # Unit tests covering all modules
```

## Key Technical Concepts Demonstrated

| Concept | Implementation |
|---------|----------------|
| Windows Desktop support | Symptom-driven diagnostic engine for Win 7/8/10/11 issues |
| Active Directory | Account lockout, GPO, Exchange mailbox, licence, MFA remediation workflows |
| Network troubleshooting | DNS/DHCP, VOIP QoS, ClearPass 802.1X, Sonicwall firewall, HP Aruba switch |
| SLA management | P1=1h, P2=4h, P3=8h, P4=24h breach detection with compliance metrics |
| Equipment deployment | Imaging → AD join → configuration lifecycle with step-by-step checklists |
| Operational checks | Backup, security, patch, network, AD replication checks with prioritised action plans |
| Multi-venue support | Venue-based filtering, routing, and reporting across hospitality sites |

## Setup

```bash
pip install -r requirements.txt
pytest -v
```

## Sample Output

```
ticket_triage: 7 open tickets — 1 P1, 3 P2, SLA compliance: 71.4%
windows_ad: 4 AD issues — 2 critical (locked out, GPO failure)
network: 4 faults — 1 site-impacting (DNS failure), health: 40/100
deployment: 3 deployments — 1 complete, 2 pending
daily_checks: 5 checks — 2 pass, 1 fail, 2 warning, health: 55/100
```
