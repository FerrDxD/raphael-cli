# Governance Document: Project RAPHAEL (CLI Edition)
**Responsive Autonomous Personal Hub for Analytical & Executive Logic**

* **Versi Dokumen:** 1.0.0
* **Status:** Active — Governs all project operations
* **Tanggal Efektif:** 2026-11-27
* **Review Periode:** Setiap 6 bulan (Mei & November)
* **Referensi:** PRD v3.0 §13, §14; ARCHITECT.md v2.0 §12; DESIGN.md v2.0; AGENTS.md v2.0

---

## 1. Visi & Prinsip Governance

Project RAPHAEL adalah **open source project yang sustainable, transparent, dan community-driven**. Governance ini dirancang untuk:

| Prinsip | Deskripsi |
| :--- | :--- |
| **Meritokrasi Transparan** | Keputusan berbasis kontribusi nyata, bukan senioritas atau afiliasi |
| **User-First** | Kebutuhan penulis/peneliti/kreator (target audience) adalah prioritas #1 |
| **Local-First Ethics** | Tidak ada telemetri default, tidak ada vendor lock-in, data sovereignty penuh |
| **Security by Default** | Supply chain security, plugin sandboxing, responsible disclosure |
| **Inclusive & Accessible** | i18n, a11y, CoC enforcement, contributor ladder yang jelas |
| **Sustainable Funding** | Transparansi keuangan, maintainer support, infrastructure funding |

---

## 2. Peran & Tanggung Jawab (Roles & Responsibilities)

### 2.1 Project Lead (BDFL — Benevolent Dictator For Now)
| Aspek | Detail |
| :--- | :--- |
| **Mandate** | Visi strategis, breaking changes, security releases, funding decisions |
| **Seleksi** | Founder (initial) → Election post-v1.0 (simple majority, core maintainers vote) |
| **Term** | 12 bulan, renewable |
| **Accountability** | Quarterly report to community; recall vote (2/3 core maintainers) |

### 2.2 Core Maintainers (3–5 orang)
| Aspek | Detail |
| :--- | :--- |
| **Tanggung Jawab** | Merge rights, RFC approval, release management, CoC enforcement, plugin review |
| **Kriteria** | Sustained contributions (6+ bln), 10+ merged PRs, domain expertise, community trust |
| **Seleksi** | Nomination by existing maintainer → 2-week discussion → Simple majority vote |
| **Term** | Tanpa batas (active status reviewed quarterly) |
| **Removal** | Voluntary resignation, 12 bln inactivity, CoC violation, 2/3 vote |

### 2.3 Plugin Maintainers
| Aspek | Detail |
| :--- | :--- |
| **Tanggung Jawab** | Review plugin PRs, registry curation, compatibility testing, security triage |
| **Seleksi** | Plugin author + 1 core maintainer endorsement → Auto-approved |
| **Scope** | Hanya plugin yang mereka maintain + cross-plugin dependencies |

### 2.4 Security Team
| Aspek | Detail |
| :--- | :--- |
| **Tanggung Jawab** | Vulnerability triage, disclosure coordination, patch release, security advisories |
| **Anggota** | 2 Core Maintainers + 1 External Security Researcher (rotating) |
| **SLA** | Critical: 24 jam triage, 72 jam patch; High: 72 jam triage, 7 hari patch |

### 2.5 Documentation Lead
| Aspek | Detail |
| :--- | :--- |
| **Tanggung Jawab** | Docs architecture, translations, tutorial quality, API reference accuracy |
| **Seleksi** | Volunteer + maintainer approval |

### 2.6 Release Manager (Rotating per Release)
| Aspek | Detail |
| :--- | :--- |
| **Tanggung Jawab** | Cut branch, choreo release, verify artifacts, publish, announce |
| **Rotasi** | Setiap minor release; core maintainers take turns |

---

## 3. Proses Pengambilan Keputusan (Decision Making Process)

### 3.1 RFC (Request for Comments) — Untuk Perubahan Substanial

> **Trigger:** Breaking changes, new plugin capabilities, architecture changes, governance changes, security policy changes.

| Tahap | Proses | Waktu | Output |
| :--- | :--- | :--- | :--- |
| **1. Idea** | GitHub Discussion (category: `RFC`) | 2 minggu | Diskusi awal, interest check |
| **2. Draft RFC** | PR ke `rfcs/NNNN-short-title/` (MADR format) | 2 minggu review | RFC document dengan: Motivation, Design, Alternatives, Drawbacks, Migration Plan |
| **3. Review** | Core maintainers + community review | 2 minggu | Comments, suggestions, objections |
| **4. Decision** | Core maintainers vote (simple majority) | 1 minggu | **Accepted** / **Rejected** / **Deferred** (dengan alasan) |
| **5. Implementation** | Tracking issue → PR(s) → Review → Merge | Per milestone | Implementation PRs linked to RFC |
| **6. Finalization** | RFC status updated: `accepted`, `rejected`, `superseded` | Saat merge | RFC diarsipkan di `rfcs/` |

**RFC Template:** `docs/adr/template.md` (MADR format)
**RFC Index:** `rfcs/README.md` (auto-generated)

### 3.2 ADR (Architecture Decision Records) — Untuk Keputusan Arsitektur

> **Trigger:** Setiap keputusan arsitektur yang non-trivial (plugin protocol, sandbox model, sync engine, binary format, dll).

- Format: MADR (Markdown ADR) di `docs/adr/ADR-NNN-title.md`
- Status: `Proposed` → `Accepted` / `Rejected` / `Superseded`
- Referensi dari PRD, ARCHITECT, DESIGN, AGENTS

### 3.3 Lazy Consensus — Untuk Perubahan Rutin

> **Trigger:** Bug fixes, docs updates, minor features, dependency updates, test improvements.

- **Proses:** PR dibuka → 48 jam review window → Jika tidak ada objeksi core maintainer → Merge
- **Objeksi:** Core maintainer dapat meminta RFC jika merasa perubahan memerlukannya

### 3.4 Emergency Decisions — Security/Critical Bugs

- **Authority:** Project Lead + 1 Core Maintainer (minimum)
- **Process:** Private coordination → Patch → Release → Public disclosure (per SECURITY.md)
- **Post-mortem:** Required within 7 hari (RFC/ADR jika perlu perubahan permanen)

---

## 4. Kontributor Path (Contributor Ladder)

```
┌─────────────────────────────────────────────────────────────────┐
│                    PROJECT LEAD (Elected)                       │
└─────────────────────────────┬───────────────────────────────────┘
                              │
┌─────────────────────────────▼───────────────────────────────────┐
│                  CORE MAINTAINERS (3-5)                         │
│  Merge rights, RFC vote, Release mgmt, CoC, Plugin review      │
└─────────────────────────────┬───────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
┌───────────────┐     ┌───────────────┐     ┌───────────────┐
│PLUGIN MAINT.  │     │SECURITY TEAM  │     │DOCS LEAD      │
│(per plugin)   │     │(rotating)     │     │(appointed)    │
└───────┬───────┘     └───────┬───────┘     └───────┬───────┘
        │                     │                     │
        └─────────────────────┼─────────────────────┘
                              │
┌─────────────────────────────▼───────────────────────────────────┐
│              REGULAR CONTRIBUTORS (3+ merged PRs)               │
│  Issue triage, PR review, plugin development, docs, testing    │
└─────────────────────────────┬───────────────────────────────────┘
                              │
┌─────────────────────────────▼───────────────────────────────────┐
│                   FIRST-TIME CONTRIBUTORS                       │
│  Good first issues, docs typos, translations, bug reports      │
└─────────────────────────────────────────────────────────────────┘
```

### Promotion Criteria
| Level | Requirements | Approval |
| :--- | :--- | :--- |
| **First-time → Regular** | 3+ merged PRs (code/docs/test/plugin) + 1 maintainer endorsement | Auto |
| **Regular → Core Maintainer** | 6+ bln active, 10+ PRs, domain expertise, community trust, CoC clean | Nomination + Vote |
| **Regular → Plugin Maintainer** | Own/maintain a plugin in registry | Auto (with core endorsement) |
| **Core → Project Lead** | Election (simple majority, core maintainers) | Vote |

---

## 5. Code of Conduct (CoC) Enforcement

### 5.1 Adopted Standard
**Contributor Covenant v2.1** — Lihat `CODE_OF_CONDUCT.md`

### 5.2 Enforcement Process
| Tahap | Aksi | Timeline | Authority |
| :--- | :--- | :--- | :--- |
| **1. Report** | Private report via `conduct@raphael-cli.dev` (GPG encouraged) | Immediate | Security Team |
| **2. Triage** | Assess severity, conflicts of interest | 24 jam | Security Team |
| **3. Investigation** | Gather evidence, interview parties (anonymized) | 72 jam | Security Team |
| **4. Decision** | Warning / Temp Ban (1-30 hari) / Perm Ban / No Action | 24 jam post-investigation | Security Team + Project Lead |
| **5. Appeal** | Request review (new evidence or process error) | 14 hari | Project Lead (final) |
| **6. Transparency** | Anonymized quarterly report (stats only) | Quarterly | Project Lead |

### 5.3 Severity Guidelines
| Severity | Contoh | Tindakan Default |
| :--- | :--- | :--- |
| **Low** | Off-topic, minor rudeness, first-time minor CoC breach | Warning, education |
| **Medium** | Repeated low, harassment (non-targeted), exclusionary language | Temp ban (7-14 hari) |
| **High** | Targeted harassment, doxxing, hate speech, sexual harassment | Temp ban (30 hari) → Perm ban review |
| **Critical** | Threats of violence, illegal activity, child exploitation | Immediate perm ban + legal referral |

---

## 6. Plugin Governance (Registry & Review)

### 6.1 Plugin Registry Policy
- **Hosting:** GitHub Pages (`https://plugins.raphael-cli.dev/index.json`)
- **Index Format:** JSON array of plugin metadata (name, version, description, capabilities, manifest_hash, signature, download_url)
- **Updates:** Automated via `publish.yml` workflow on tagged release

### 6.2 Plugin Submission & Review
| Tahap | Proses | SLA |
| :--- | :--- | :--- |
| **1. Submit** | Plugin author: `rph plugin publish` → Creates PR to registry repo | Author-driven |
| **2. Automated Checks** | CI: bandit, semgrep, manifest validation, signature verification | < 10 menit |
| **3. Human Review** | 2 Plugin Maintainers: functionality, security, UX, compatibility | 7 hari |
| **4. Approval** | Both maintainers approve → Merge to registry → Index rebuilt | Immediate |
| **5. Rejection** | Documented reasons; author can resubmit after fixes | N/A |

### 6.3 Plugin Status Lifecycle
| Status | Deskripsi |
| :--- | :--- |
| **Bundled** | Core pack, shipped in binary, maintained by core team |
| **Verified** | Community plugin, passed review, signed, in registry |
| **Community** | In registry, passed automated checks, pending human review |
| **Unverified** | Local/dev mode only, unsigned, sandbox restricted |
| **Deprecated** | No longer maintained, marked in registry, warns on install |
| **Removed** | Security violation, malicious, or author request; purged from registry |

### 6.4 Plugin Security Requirements
| Requirement | Verified | Enforced |
| :--- | :--- | :--- |
| **Signed Manifest** | Cosign keyless (OIDC) | Registry reject unsigned |
| **Manifest Schema Valid** | JSON Schema validation | CI + Registry |
| **Permissions Least Privilege** | Manifest allowlist review | Human review |
| **No Obfuscated Code** | Source available, readable | Human review |
| **Dependency Scan** | `pip-audit` / `npm audit` / `cargo audit` | CI |
| **Capability Token Validation** | Plugin verifies JWT on every call | Runtime (core enforces) |

---

## 7. Release Management

### 7.1 Versioning Strategy
- **Core CLI:** SemVer `MAJOR.MINOR.PATCH` (e.g., `0.4.0`, `1.0.0`)
- **Plugin Protocol:** Separate version `plugin-protocol: X.Y.Z` (e.g., `1.0.0`)
- **Schema Version:** `schema: X.Y.Z` (data model, configs)
- **Compatibility Matrix:** Published in `docs/compatibility.md`

### 7.2 Release Cadence
| Type | Frequency | Branch | Process |
| :--- | :--- | :--- | :--- |
| **Patch** | Setiap 2 minggu / as needed | `release/v0.x` | Bug fixes only, no new features |
| **Minor** | Setiap 6 minggu | `release/v0.x` | New features, backward compatible |
| **Major** | Per roadmap (v1.0, v2.0) | `main` → `release/v1.0` | Breaking changes, migration guide |
| **Security** | As needed (SLA) | Patch branch | Expedited, minimal change |

### 7.3 Release Checklist (Per Release)
- [ ] All CI passes (test, mutation, security, contract)
- [ ] Binary builds for all 5 platforms (linux-x64, linux-arm64, macos-x64, macos-arm64, windows-x64)
- [ ] Cosign signatures + checksums + SBOM + Provenance attached
- [ ] Changelog updated (Keep a Changelog format)
- [ ] Migration guide (if breaking changes)
- [ ] Plugin compatibility verified (core pack + top 10 community)
- [ ] Documentation updated (Docusaurus deploy)
- [ ] Staged rollout: 10% → 50% → 100% (auto-update channel)
- [ ] Announcement: GitHub Release, Discord, Blog, Social media

### 7.4 LTS (Long Term Support) Policy
- **v1.0+:** 12 bulan LTS dari rilis major
- **Support:** Security patches only (no features)
- **Backport:** Critical/security fixes backported to LTS branch
- **Announcement:** 6 bulan sebelum EOL

---

## 8. Security Policy & Vulnerability Disclosure

### 8.1 Scope (In Scope)
- Core CLI (`rph`, `raphael`, `raphaeld`)
- Daemon (HTTP API, IPC, plugin host)
- Plugin protocol (JSON-RPC, capability tokens, sandbox)
- Core plugin pack (zotero, obsidian, scrivener, academic-cite, screenplay, git-sync)
- Binary distribution (Nuitka build, auto-update)
- Configuration & data handling (vault, DB, rules)

### 8.2 Out of Scope
- Third-party plugins (community responsibility, but we coordinate)
- Ollama / llama.cpp (upstream)
- Operating system / hardware vulnerabilities
- Social engineering / physical access

### 8.3 Disclosure Process
1. **Report:** `security@raphael-cli.dev` (GPG: `keys.asc` in repo root)
2. **Acknowledge:** Within 24 jam (auto-reply + human)
3. **Triage:** Security Team assesses severity (CVSS 4.0)
4. **Fix:** Develop patch in private fork
5. **Coordinate:** If third-party affected, coordinate with them
6. **Release:** Security release (patch version) + GitHub Security Advisory
7. **Disclose:** Public advisory after release (90 hari max hold)
8. **Credit:** Reporter credited (unless anonymous requested)

### 8.4 Severity SLA
| Severity | CVSS 4.0 | Triage | Patch Release |
| :--- | :--- | :--- | :--- |
| **Critical** | 9.0–10.0 | 24 jam | 72 jam |
| **High** | 7.0–8.9 | 48 jam | 7 hari |
| **Medium** | 4.0–6.9 | 72 jam | 30 hari |
| **Low** | 0.1–3.9 | 7 hari | Next minor |

---

## 9. Funding & Financial Transparency

### 9.1 Funding Sources
- **GitHub Sponsors** (individual & organization)
- **OpenCollective** (transparent expenses)
- **Grants** (NLnet, Mozilla, Sovereign Tech Fund, etc.)
- **Corporate Sponsorship** (badge on README, no decision influence)

### 9.2 Expense Categories
| Kategori | Contoh | Approval |
| :--- | :--- | :--- |
| **Infrastructure** | CI/CD minutes, registry hosting, domain, monitoring | Core Maintainers |
| **Maintainer Stipends** | Monthly honorarium for active core maintainers | Project Lead + Community Vote |
| **Conference/Travel** | Speaking at conferences, sprints | Project Lead |
| **Security Audits** | Third-party penetration testing | Security Team |
| **Swag/Branding** | Stickers, shirts, design assets | Docs Lead |
| **Legal/Compliance** | Trademark, legal review | Project Lead |

### 9.3 Transparency Requirements
- **Quarterly Financial Report:** Published on OpenCollective + GitHub Discussion
- **Annual Summary:** Blog post with totals, major expenses, funding sources
- **Real-time:** OpenCollective page shows all transactions (opt-in for privacy)

---

## 10. Trademark & Branding Policy

### 10.1 Protected Marks
- **Name:** "RAPHAEL", "raphael-cli", "rph"
- **Logo:** Distinctive "R" glyph + wordmark (in `assets/logo/`)
- **Tagline:** "Responsive Autonomous Personal Hub for Analytical & Executive Logic"

### 10.2 Permitted Uses
- Referring to the project truthfully
- "Built with RAPHAEL" badge for plugins/tools
- Community events (meetups, conferences) — notification appreciated

### 10.3 Prohibited Uses
- Forking with same name (must rename)
- Commercial products using name without permission
- Implying endorsement by core team
- Modified logos without approval

### 10.4 Enforcement
- Friendly request first → Cease & desist if needed
- Trademark registered (pending) for legal backing

---

## 11. Communication Channels

| Channel | Purpose | Moderation |
| :--- | :--- | :--- |
| **GitHub Issues** | Bug reports, feature requests, RFCs | Core Maintainers |
| **GitHub Discussions** | RFC discussion, Q&A, announcements, show-and-tell | Core Maintainers |
| **Discord** (`discord.gg/raphael-cli`) | Real-time chat, #general, #plugin-dev, #showcase, #help, #off-topic | Mod team (Core + volunteers) |
| **Mailing List** (`announce@raphael-cli.dev`) | Security advisories, major releases, governance changes | Project Lead only |
| **Blog** (`blog.raphael-cli.dev`) | Release notes, tutorials, deep dives, governance updates | Docs Lead |
| **Social Media** (X, LinkedIn, Mastodon) | Announcements, highlights, community shoutouts | Project Lead + Docs Lead |

---

## 12. Conflict Resolution

### 12.1 Technical Disagreements
1. **Discuss in PR/Issue** — Keep it technical, reference data
2. **Escalate to RFC** — If impacts architecture/breaking change
3. **Core Maintainer Vote** — Simple majority
4. **Project Lead Decides** — If tie or deadlock (rare)

### 12.2 Interpersonal Conflicts
1. **Direct Conversation** — Encouraged first
2. **Mediation** — Neutral core maintainer mediates
3. **CoC Process** — If harassment/abuse involved
4. **Project Lead Decision** — Final binding

### 12.3 Governance Disputes
- **Propose Amendment** — RFC to change GOVERNANCE.md
- **Community Vote** — All regular contributors (1 PR+ merged) eligible
- **Supermajority Required** — 2/3 for governance changes

---

## 13. Amendment Process (Changing This Document)

| Tahap | Proses | Threshold |
| :--- | :--- | :--- |
| **1. Propose** | RFC (category: `Governance`) | Any Regular Contributor |
| **2. Discuss** | 4 minggu minimum discussion period | Community |
| **3. Vote** | All Regular Contributors (3+ merged PRs) | 2/3 supermajority |
| **4. Ratify** | Project Lead signs off | Required |
| **5. Effect** | Immediate upon merge to `main` | — |

**Exceptions:** Typos, formatting, link fixes → Lazy consensus (48 jam, no objection)

---

## 14. Dissolution & Succession

### 14.1 Project Dissolution
- **Trigger:** Project Lead + 2/3 Core Maintainers vote, OR zero activity 24 bulan
- **Process:** Archive repos, publish final report, transfer assets (domains, trademarks) to non-profit (e.g., Software Freedom Conservancy) or community-elected stewards
- **Data:** User vaults unaffected (local-first); export tools provided

### 14.2 Succession Planning
- **Project Lead Vacancy:** Core Maintainers elect interim (30 hari) → Full election
- **Core Maintainer Vacancy:** Nomination + vote within 60 hari
- **Bus Factor:** Minimum 3 people with release/infrastructure access at all times

---

## 15. Lampiran (Appendices)

### Appendix A: Quick Reference — Decision Rights Matrix

| Decision Type | Authority | Process |
| :--- | :--- | :--- |
| Bug fix / docs / minor feature | Core Maintainer (lazy consensus) | PR → 48h |
| New feature (non-breaking) | Core Maintainers (majority) | RFC optional |
| Breaking change / Architecture | Core Maintainers (majority) | RFC required |
| Plugin capability API change | Core Maintainers (majority) | RFC required |
| Plugin registry acceptance | 2 Plugin Maintainers | Review checklist |
| Security patch release | Security Team + Project Lead | Emergency process |
| Governance change | All Regular Contributors | RFC + 2/3 vote |
| Project Lead election | Core Maintainers | Simple majority |
| Funding allocation > $1000 | Project Lead + Community Vote | Transparent proposal |

### Appendix B: Contact Points
| Role | Contact | GPG Key |
| :--- | :--- | :--- |
| **Security Team** | `security@raphael-cli.dev` | `keys.asc` (repo root) |
| **Conduct Team** | `conduct@raphael-cli.dev` | `keys.asc` |
| **Project Lead** | `lead@raphael-cli.dev` | `keys.asc` |
| **General** | `hello@raphael-cli.dev` | — |

### Appendix C: Related Documents
- `CODE_OF_CONDUCT.md` — Contributor Covenant v2.1
- `CONTRIBUTING.md` — Development setup, PR guidelines, issue templates
- `SECURITY.md` — Vulnerability disclosure, scope, PGP keys
- `docs/adr/template.md` — MADR template for ADRs
- `rfcs/template.md` — RFC template
- `COMPATIBILITY.md` — Version compatibility matrix (core, plugin-protocol, schema)

---

**Dokumen ini adalah *living document* — diperbarui melalui proses RFC.**
Versi terbaru selalu di `main` branch. Perubahan signifikan diumumkan via mailing list & blog.