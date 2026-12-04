# RetailPulse — Business Insights & Recommendations

Prepared for marketplace leadership based on **99,441 orders** (**93,358 unique delivered customers**) in the Olist Brazilian E-commerce dataset.

---

### 1. Growth Is Volume-Driven, While AOV Has Plateaued
- **Evidence:** Monthly delivered revenue grew from **R\$127.5k** (Jan 2017) to a Black Friday peak of **R\$1.15M** (Nov 2017, +53.55% MoM), before stabilizing at **R\$0.97M–R\$1.13M/month** in 2018. Over the same 20 months, Average Order Value stayed flat between **R\$146.25 and R\$175.44**.
- **Business meaning:** Top-line growth relied almost entirely on acquiring new buyers rather than increasing basket size.
- **Recommended action:** Introduce cart-level cross-sell bundles and free-shipping thresholds (e.g., free freight above R\$180) in top categories like `health_beauty` and `bed_bath_table` to lift AOV by 10–15%.

### 2. Retention Is the Core Structural Weakness (97% One-Time Buyers)
- **Evidence:** **97.0%** of delivered customers (**90,557**) purchased only once, generating **94.4%** of revenue (**R\$14.56M**). Only **3.0%** (**2,801** customers) placed 2+ orders, yet their average LTV is nearly double (**R\$308.53 vs R\$160.73**). Month-1 cohort retention is consistently **0.18%–0.62%**.
- **Business meaning:** The marketplace is paying customer acquisition costs repeatedly without capturing repeat purchase compounding.
- **Recommended action:** Target the **16,083 "Recent Buyers"** (avg recency 42 days) with an automated 30-day post-delivery email/WhatsApp voucher (10% off second order) while purchase intent is still warm.

### 3. Delivery Delays Above 3 Days Destroy Customer Satisfaction
- **Evidence:** **90.48%** of orders arrive early and average **4.30/5** stars (9.16% low scores <=2). When delivery is **4–7 days late**, average score collapses to **2.32** (61.25% low scores); at **8+ days late**, it drops to **1.73** (78.32% low scores).
- **Business meaning:** Late deliveries are the clearest operational driver of 1–2 star reviews and customer defection.
- **Recommended action:** Flag sellers whose carrier handoff exceeds SLA before the estimated delivery date, and trigger proactive apology + small freight-credit vouchers whenever an order crosses 3 days late.

### 4. Revenue Is Heavily Concentrated in Three Southeastern States
- **Evidence:** **SP (37.42%, R\$5.77M)**, **RJ (13.33%, R\$2.06M)**, and **MG (11.80%, R\$1.82M)** account for **62.55%** of total delivered revenue. Meanwhile, **BA** has a higher AOV (**R\$181.55 vs R\$142.46 in SP**), partly due to higher freight costs.
- **Business meaning:** Marketplace logistics and seller inventory are heavily Southeast-centric, creating high shipping friction for North/Northeast buyers.
- **Recommended action:** Onboard regional sellers or fulfillment hubs near Salvador (BA) and Recife to cut freight share and delivery lead times outside the Southeast.

### 5. Win-Back Should Prioritize "Dormant High-Spenders" Over Blanket Discounts
- **Evidence:** K-Means RFM segmentation (`k=4`) identified **32,189 "Dormant High-Spenders"** (34.5% of customers, avg spend **R\$295.71**, avg recency **272 days**) versus **42,285 "Low-Value Dormant"** customers (avg spend **R\$68.19**).
- **Business meaning:** Offering flat discounts to all lapsed users wastes margin on low-ticket one-timers.
- **Recommended action:** Focus paid retargeting and category-specific win-back campaigns exclusively on **Dormant High-Spenders** and **Repeat Loyalists** (2,801 customers).

### 6. Repeat/Churn Modeling Has Weak Absolute Signal, but Still Delivers 2.13x Targeting Lift
- **Evidence:** On the **49,237** pre-`2018-02-01` customer cohort, only **336 (0.68%)** repeat-purchased within 90 days (`136 / 14,772 = 0.92%` in the chronological test set). Because 99%+ of customers do not repeat in 90 days, a dumb baseline predicting "all churn" gets **99.08% accuracy** with **0.00 F1** on repeat buyers. Flipping the target to the rare repeat class (`repeat_90d = 1`), Logistic Regression achieved **0.0111 precision, 0.6471 recall, 0.0219 F1, 0.0288 PR-AUC, 0.6207 ROC-AUC**, and Random Forest achieved **0.0187 precision, 0.2132 recall, 0.0344 F1, 0.0206 PR-AUC, 0.6354 ROC-AUC**. However, targeting the **top 10%** scored customers captures **29 of 136 repeat buyers (21.3% vs 10.0% random = 2.13x lift)**.
- **Business meaning:** The model has weak absolute predictive power because Olist is 97% one-time buyers and lacks behavioral data (browsing sessions, cart abandonment, search, email clicks). It should **not** be used for automated decisions, though its ranking still doubles campaign efficiency over random outreach.
- **Recommended action:** Pair the model's **2.13x top-decile ranking** with RFM segments for low-cost email/voucher tests today, and instrument web/app clickstream events before investing in heavier ML.
