# StockSense Weekly Clinic Review: Week of 2026-11-02

**Audience:** Trust Coordinators & Central Store Pharmacist  
**Network:** Vanamitra Rural Health Network (12 Rural Primary Clinics)  
**Reporting Period Starting:** `2026-11-02`  

---

## 1. Network Availability Executive Summary

- **Trust-Level Availability KPI:** **44.4%**
  *(Target: $\ge 95\%$ continuous availability across all clinic-medicine lines)*
- **Target Compliance:** **4 of 9** clinic-medicine combinations met or exceeded the 95% target.
- **Total Stockout Days Documented:** **10 facility-days** across the monitored network.

---

## 2. Priority Watchlist: 5 Lowest Availability Lines

These clinic-medicine lines experienced the most frequent stockouts, where patient care was most vulnerable:

| Clinic ID | Medicine | Days Recorded | Stockout Days | Availability Rate | Status |
|---|---|:---:|:---:|:---:|:---:|
| `VRH-01` | Oral rehydration salts (`ORS`) | 6 | 3 | **50.0%** | CRITICAL |
| `VRH-02` | Oral rehydration salts (`ORS`) | 6 | 2 | **66.7%** | CRITICAL |
| `VRH-03` | Amoxicillin 250 mg (`AMX250`) | 6 | 2 | **66.7%** | CRITICAL |
| `VRH-03` | Paracetamol 500 mg (`PCM500`) | 6 | 2 | **66.7%** | CRITICAL |
| `VRH-03` | Oral rehydration salts (`ORS`) | 6 | 1 | **83.3%** | WARNING |

---

## 3. Recommended Medicine Indents (URGENT & SOON)

Central store dispatch recommendations for this week. Quantities are shown in base units and rounded up to commercial dispensing packs:

| Clinic ID | Medicine | Current Stock | Days of Cover | Indent Quantity | Dispatch Requirement | Urgency |
|---|---|:---:|:---:|:---:|:---:|:---:|
| `VRH-01` | Oral rehydration salts (`ORS`) | 0 | 0.0 | 200 | **4 packs** | **URGENT** |
| `VRH-02` | Oral rehydration salts (`ORS`) | 0 | 0.0 | 200 | **4 packs** | **URGENT** |
| `VRH-03` | Oral rehydration salts (`ORS`) | 0 | 0.0 | 200 | **4 packs** | **URGENT** |
| `VRH-03` | Amoxicillin 250 mg (`AMX250`) | 0 | 0.0 | 200 | **2 packs** | **URGENT** |
| `VRH-02` | Amoxicillin 250 mg (`AMX250`) | 2 | 0.2 | 200 | **2 packs** | **URGENT** |
| `VRH-01` | Paracetamol 500 mg (`PCM500`) | 25 | 0.7 | 300 | **3 packs** | SOON |
| `VRH-01` | Amoxicillin 250 mg (`AMX250`) | 10 | 0.7 | 300 | **3 packs** | SOON |
| `VRH-03` | Paracetamol 500 mg (`PCM500`) | 50 | 1.6 | 300 | **3 packs** | SOON |
| `VRH-02` | Paracetamol 500 mg (`PCM500`) | 130 | 3.4 | 200 | **2 packs** | SOON |

---

## 4. Unusual Ledger Entries Requiring Coordinator Verification

Potential typing errors, unexpected spikes, or bulk issues flagged by automated anomaly detection:

| Date | Clinic ID | Medicine | Issued Qty | Expected Qty | Anomaly Score | Method | Flag Reason / Coordinator Note |
|---|---|---|:---:|:---:|:---:|:---:|---|
| 2026-11-04 | `VRH-03` | Paracetamol 500 mg (`PCM500`) | 200 | 40 | 4.2 | `robust_z` | Spike in issue quantity (5x daily average) |
| 2026-11-04 | `VRH-01` | Oral rehydration salts (`ORS`) | 100 | 22 | 3.8 | `robust_z` | Sudden high issue quantity after 2 days of stockout |
| 2026-11-02 | `VRH-02` | Paracetamol 500 mg (`PCM500`) | 100 | 38 | 3.5 | `isolation_forest` | Unusual issue volume compared to historical pattern |

---

## 5. Visual Availability Analysis

### Heatmap Table: Availability by Clinic and Medicine
![Medicine Availability Heatmap](availability_heatmap.png)

### Stockout Distribution by Clinic
![Total Stockout Days by Clinic](stockout_by_clinic.png)

---
*Report generated automatically by StockSense Integration Engine.*
