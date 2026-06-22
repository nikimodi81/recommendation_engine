# Real-Time Financial Transaction Streaming & Fraud Detection Pipeline (CoreBanking-to-MobileApp/FraudAnalytics)

This document details the enterprise integration architecture connecting core **Legacy Banking Mainframes** (source) to real-time **Customer Mobile Applications** and **Fraud Analytics Engines** (targets).

## 1. Executive Summary & Flow Name
* **Integration Flow Name:** `Core Banking Transaction Event Hub`
* **Pattern:** Change Data Capture (CDC) with Streaming Analytics
* **Goal:** Capture database modifications on core banking systems in real-time, stream them to analytical engines to flag fraud instantly, and push transaction receipts to mobile users.

---

## 2. Technology Stack & Component Roles

| Component | Technology | Primary Role in the Middleware |
| :--- | :--- | :--- |
| **Event Streaming** | **Confluent Kafka** | Acts as the real-time pipeline. Receives Change Data Capture (CDC) events directly from mainframe database logs. |
| **ETL / Data Integration** | **Informatica** | Runs real-time/streaming ETL pipelines to join Kafka transactions with customer risk data, loading it into the Fraud Analytics Engine. |
| **Orchestration / ESB** | **TIBCO BusinessWorks** | Listens to transactional topics on Kafka, calls account validation rules, and constructs notification payloads. |
| **API Management** | **Apigee** | Exposes secure Web Socket/REST API endpoints to push notifications to customer Mobile Apps. |
| **Batch File Transfer** | **IBM MFT** | Transfers encrypted end-of-day bank statement files (EOD) from the mainframe to clearinghouses. |

---

## 3. High-Level Architecture Diagram

```mermaid
graph TD
    subgraph Source [Core Banking Mainframe]
        Mainframe_DB[(Mainframe DB)]
        CDC_Connector[CDC / log reader]
        Mainframe_DB -->|Transactions| CDC_Connector
    end

    subgraph Middleware [Integration Platform Middleware]
        Kafka{Confluent Kafka}
        Informatica[Informatica Streaming]
        TIBCO[TIBCO ESB]
        Apigee[Apigee Gateway]
    end

    subgraph Targets [Downstream Systems]
        FraudDB[(Fraud Analytics DB)]
        MobileApp[Customer Mobile App]
    end

    %% Flow lines
    CDC_Connector -->|Publish CDC Events| Kafka
    Kafka -->|Consume Transaction Stream| Informatica
    Kafka -->|Consume for Notification| TIBCO
    Informatica -->|Enriched Risk Loading| FraudDB
    TIBCO -->|Push Payload| Apigee
    Apigee -->|Secure Push Notification| MobileApp
```

---

## 4. Detailed Integration Flows

### Real-Time Transaction Alerting & Ingestion
1. **Trigger:** A customer swipes their credit card. The transaction commits to the mainframe database.
2. **Change Data Capture (CDC):** A log reader (such as IBM InfoSphere CDC or Q-Replication) detects the database change and instantly publishes the raw transaction record to Confluent Kafka on topic `banking.transactions.raw`.
3. **Dual Stream Processing:**
   * **Path A - Fraud Scoring:** **Informatica** consumes events from Kafka, joins the transaction records with static customer credit scores, and loads the data into the **Fraud Analytics Database** where scoring algorithms evaluate risk.
   * **Path B - Notification:** **TIBCO** consumes the same transaction event from Kafka. It translates the raw record into a readable transaction notification format (e.g., "You spent $20 at Target").
4. **Mobile Delivery:** TIBCO passes the formatted notification payload to **Apigee**. Apigee applies security policies and invokes the Firebase/Apple Notification Service API to push the alert to the **Customer Mobile App**.
