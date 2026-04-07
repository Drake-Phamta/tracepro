# Trace Pro — Gap Analysis

> This document tracks the gap between the current demo scaffold and a production-grade industrial traceability system.
> It exists to ensure honesty about what is baseline, mock, or placeholder.

## Decoder Gaps

| Area | Current Status | Production Requirement | Gap |
|---|---|---|---|
| QR decode | pyzbar baseline | Commercial SDK (Cognex, Keyence) or hardened open-source | Baseline only; not validated on noisy/damaged/low-contrast industrial images |
| DataMatrix decode | pylibdmtx baseline | Commercial SDK with DPM support | Baseline only; limited DPM (Direct Part Marking) support |
| Code grading | Not implemented | ISO 15416/15415 grading | Not in scope for V1 |
| Multi-code detection | Basic composite decoder | Robust multi-code multi-type | Order of decoder attempts, not parallel |

## Data Gaps

| Area | Current Status | Production Requirement | Gap |
|---|---|---|---|
| Training data | Synthetic QR images only | Real annotated industrial images | No real customer data yet |
| DataMatrix samples | Placeholder images | Real DPM/etched/printed samples | Placeholder generator, not real DM |
| Dataset diversity | Clean synthetic samples | Varying lighting, angles, damage | Synthetic images do not capture real variation |

## Infrastructure Gaps

| Area | Current Status | Production Requirement | Gap |
|---|---|---|---|
| Camera integration | None | GigE Vision / USB3 SDK | Out of scope V1 |
| Real-time pipeline | None | Line-speed processing | Out of scope V1 |
| Database | File-based JSON | PostgreSQL or similar | Sufficient for demo, not for scale |
| Authentication | None | Role-based access control | Out of scope V1 |
| Deployment | localhost only | Containerized / edge deploy | Not addressed V1 |

## Integration Gaps

| Area | Current Status | Production Requirement | Gap |
|---|---|---|---|
| MES/ERP | Mock connector (file + simulated REST) | Real OPC-UA, MQTT, or REST to customer MES | Mock only |
| PLC integration | None | Real PLC pass/fail signals | Out of scope V1 |
| Historian | None | Data historian archiving | Out of scope V1 |

## Quality & Validation Gaps

| Area | Current Status | Production Requirement | Gap |
|---|---|---|---|
| Accuracy validation | Synthetic data only | Validated on customer data with acceptance criteria | Cannot validate without real data |
| Performance benchmarks | None | Latency / throughput on target hardware | No hardware available |
| Regulatory compliance | None | Industry-specific compliance (pharma, auto) | Not addressed V1 |

## Recommendations for Production Path

1. **Acquire real customer data** — essential for any accuracy claims.
2. **Evaluate commercial SDKs** — pyzbar/pylibdmtx are baselines, not production decoders.
3. **Add camera SDK integration** — required for real hardware deployment.
4. **Add database backend** — replace JSON files for scale.
5. **Add user authentication** — required for multi-user / multi-customer.
6. **Conduct grading certification** — if customer requires ISO-grade barcode assessment.
7. **Performance testing** — benchmark latency on target hardware.

---

*Last updated: Milestone 1*
*Status: Initial gap analysis based on scaffold design*
