# Hybrid Real-Time and Batch Data Pipeline: SAP ERP to Enterprise Data Warehouse

This document outlines the architecture, technology stack, and end-to-end data flows for the Enterprise Integration Platform middleware connecting **SAP ERP** (source) to the **Enterprise Data Warehouse (EDW)** (target). 

## 1. Executive Summary & Flow Name
* **Integration Flow Name:** `OmniChannel Data Synchronization Pipeline (SAP-to-EDW)`
* **Pattern:** Hybrid Lambda Architecture (Real-time Event Streaming + Batch Managed File Transfer)
* **Goal:** To ingest, transform, and load SAP transactional data (real-time updates) and master/bulk data (nightly batches) securely and reliably into the Data Warehouse.

---

## 2. Technology Stack & Component Roles

| Component | Technology | Primary Role in the Middleware |
| :--- | :--- | :--- |
| **API Management** | **Apigee** | Secures, throttles, and exposes RESTful API endpoints for inbound queries, real-time lightweight transactions, and system monitoring. |
| **Orchestration / ESB** | **TIBCO BusinessWorks / EMS** | Acts as the real-time Enterprise Service Bus (ESB). Listens to SAP IDocs/RFCs, orchestrates light transformations, routes messages, and handles protocol mediation. |
| **Event Streaming** | **Confluent Kafka** | The high-throughput event streaming backbone. Decouples TIBCO (ingestion) from Informatica (processing) and buffers messages for real-time consumers. |
| **Batch File Transfer** | **IBM MFT (Managed File Transfer)** | Ensures highly secure, guaranteed delivery of bulk files (large CSVs, database dumps, ledger exports) from SAP local directories to the staging area. |
| **ETL / Data Integration** | **Informatica PowerCenter / IICS** | Executes complex data transformations, data cleansing, aggregations, and high-performance loading (ELT/ETL) into the Target Warehouse. |

---

## 3. High-Level Architecture Diagram

```mermaid
graph TD
    %% Source System
    subgraph Source [SAP ERP System]
        SAP_DB[(SAP DB)]
        SAP_Outbound[SAP Outbound Interface]
        SAP_DB -->|Real-Time Triggers / IDocs| SAP_Outbound
        SAP_DB -->|Batch Job / CSV Exports| SAP_MFT_Agent[IBM MFT Agent]
    end

    %% Middleware Layer
    subgraph Middleware [Integration Platform Middleware]
        %% Hot Path (Real-time)
        Apigee[Apigee API Gateway]
        TIBCO[TIBCO ESB / ActiveMatrix]
        Kafka{Confluent Kafka}
        
        %% Cold Path (Batch)
        IBM_MFT[IBM MFT Hub]
        Stage_NAS[Staging NAS / S3]
        
        %% Core Processing
        Informatica[Informatica ETL Engine]
    end

    %% Destination
    subgraph Target [Analytics Layer]
        Warehouse[(Enterprise Data Warehouse)]
    end

    %% Flow Connectivity - Hot Path
    SAP_Outbound -->|IDoc over tRFC / Webhook| Apigee
    Apigee -->|REST API Request| TIBCO
    SAP_Outbound -->|RFC / IDoc Protocol| TIBCO
    TIBCO -->|Publish Event| Kafka
    Kafka -->|Consume Event Stream| Informatica

    %% Flow Connectivity - Cold Path
    SAP_MFT_Agent -->|Secure FTP / SSH| IBM_MFT
    IBM_MFT -->|Write Bulk File| Stage_NAS
    Stage_NAS -->|File Trigger / Read| Informatica

    %% Loading to Target
    Informatica -->|Bulk Upsert / API Loading| Warehouse
```

---

## 4. Detailed Integration Flows

To accommodate different data velocities and sizes, the integration platform utilizes a **Dual-Path Ingestion Model**:

### Path A: The Real-Time Hot Path (Transactional Updates)
*Used for low-latency, immediate data sync (e.g., Inventory Updates, Sales Order creations).*

1. **Step 1: Event Generation (SAP):** A business transaction occurs in SAP ERP (e.g., Sales Order created). SAP triggers an outbound IDoc (Intermediate Document) or calls a webhook.
2. **Step 2: API Gateway Ingress (Apigee):** If triggered via Webhook, the call is intercepted by **Apigee**. Apigee validates the SSL certificate, authenticates the OAuth token, applies rate-limiting policy, and routes the request.
3. **Step 3: ESB Orchestration (TIBCO):** TIBCO BusinessWorks receives the transaction payload (via RFC connection for IDocs, or HTTPS from Apigee). TIBCO maps the SAP-specific structure into a standard JSON/XML enterprise format.
4. **Step 4: Event Buffering (Confluent Kafka):** TIBCO publishes the structured event onto a partition-keyed Confluent Kafka topic (e.g., `sap.erp.sales-orders.v1`). The message is retained durably.
5. **Step 5: Stream Consuming & Loading (Informatica):** Informatica Cloud Integration Hub (CIH) or an Informatica streaming mapping consumes data continuously from the Kafka topic, flattens the JSON, checks master data reference integrity, and writes it directly to the Warehouse.

---

### Path B: The Bulk Batch Cold Path (Daily Reconciliation / Master Data)
*Used for high-volume, file-based data transfers (e.g., Nightly General Ledger extracts, Monthly Asset reports).*

1. **Step 1: File Creation (SAP):** A scheduled batch job in SAP exports a large dataset to a secure directory on the SAP application server in CSV/TXT format.
2. **Step 2: Managed Transfer Inception (IBM MFT):** The local IBM MFT Agent detects the file. It securely compresses, encrypts, and transfers the file to the central IBM MFT Hub.
3. **Step 3: Staging Delivery (IBM MFT):** The IBM MFT Hub places the file on a secure shared Staging NAS or Cloud Object Storage bucket (e.g., AWS S3 or Azure Blob) and verifies file checksums.
4. **Step 4: ETL Execution (Informatica):** A file-listener in Informatica is triggered by the arrival of the new file. Informatica executes a batch workflow to:
    * Read the bulk file.
    * Perform complex transformations (e.g., deduplication, aggregation, schema mapping).
    * Perform a high-performance bulk load into the Warehouse.

---

## 5. Key Design Principles & Non-Functional Requirements (NFRs)

* **Loose Decoupling:** Confluent Kafka separates the transactional ingestion (TIBCO) from database loading (Informatica), preventing target system slow-downs from affecting SAP ERP.
* **End-to-End Security:**
    * Inbound APIs are protected with OAuth2 policies in **Apigee**.
    * File transfers are encrypted in transit and at rest using **IBM MFT**.
    * Access to Kafka topics is restricted via SASL/SCRAM and TLS encryption.
* **Error Handling & Reprocessing:**
    * Failures in the Hot Path are routed to a **Dead Letter Queue (DLQ)** in Kafka.
    * TIBCO implements retry logic with exponential backoff for transient connectivity errors.
* **Data Lineage:** Informatica maintains metadata records mapping source SAP tables to target Data Warehouse target tables for auditing.
