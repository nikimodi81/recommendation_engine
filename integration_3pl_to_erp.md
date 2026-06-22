# B2B Supply Chain & Shipment Tracking Pipeline (3PL-to-ERP)

This document describes the B2B integration architecture connecting external **Third-Party Logistics (3PL)** providers (source) to the internal **Supply Chain / ERP systems** (targets).

## 1. Executive Summary & Flow Name
* **Integration Flow Name:** `3PL Shipping and Logistics Ingest Pipeline`
* **Pattern:** Secure File Ingestion & Event-Driven Shipment Status Updates
* **Goal:** Ingest bulk Advanced Shipping Notices (ASNs) securely from external vendors via managed files, and handle real-time delivery status updates via APIs.

---

## 2. Technology Stack & Component Roles

| Component | Technology | Primary Role in the Middleware |
| :--- | :--- | :--- |
| **Batch File Transfer** | **IBM MFT** | Provides secure SFTP/HTTPS endpoints for external 3PL vendors to upload large files (ASNs, Inventory Audits). |
| **ETL / Data Integration** | **Informatica** | Parses, validates, and processes incoming 3PL EDI/XML files and maps them to staging tables. |
| **API Management** | **Apigee** | Exposes real-time webhook endpoints for courier services (e.g., FedEx, UPS) to post GPS and delivery milestones. |
| **Orchestration / ESB** | **TIBCO BusinessWorks** | Orchestrates updates to the internal Supply Chain databases and fires legacy notifications. |
| **Event Streaming** | **Confluent Kafka** | Buffers real-time shipment milestone updates for downstream notifications and tracking interfaces. |

---

## 3. High-Level Architecture Diagram

```mermaid
graph TD
    subgraph Source [3PL Partners]
        Partner_Files[EDI/CSV files]
        Partner_Webhooks[Milestone Webhooks]
    end

    subgraph Middleware [Integration Platform Middleware]
        IBM_MFT[IBM MFT Server]
        Informatica[Informatica Batch]
        Apigee[Apigee Gateway]
        TIBCO[TIBCO ESB]
        Kafka{Confluent Kafka}
    end

    subgraph Targets [Supply Chain Targets]
        StagingDB[(Supply Chain Staging DB)]
        ERP[Internal ERP / SAP]
    end

    %% Flow lines - File Ingestion
    Partner_Files -->|SFTP upload| IBM_MFT
    IBM_MFT -->|Trigger ETL| Informatica
    Informatica -->|Write Bulk Records| StagingDB

    %% Flow lines - Real-time Webhooks
    Partner_Webhooks -->|HTTPS Post| Apigee
    Apigee -->|Validate & Route| TIBCO
    TIBCO -->|Publish Status| Kafka
    Kafka -->|Update Order Status| ERP
```

---

## 4. Detailed Integration Flows

### Path A: Bulk Advanced Shipping Notices (ASNs)
1. **Trigger:** A 3PL partner finishes packing a shipment and uploads an EDI/CSV document containing package details.
2. **File Transfer (IBM MFT):** The partner uploads the file to the company's secure DMZ folder hosted by **IBM MFT**. IBM MFT executes checksum validation to ensure integrity.
3. **Data Parsing (Informatica):** Once file transfer is verified, IBM MFT triggers an **Informatica** job. Informatica parses the EDI structure, converts it to relational data, executes business rules validation, and writes to the **Supply Chain Staging DB**.

### Path B: Real-Time Shipment Status Updates
1. **Trigger:** A courier scans a parcel on delivery, triggering an instant webhook call.
2. **Security Gateway (Apigee):** **Apigee** verifies the courier's digital signature and validates the webhook payload structure.
3. **Event Routing (TIBCO):** Apigee calls **TIBCO**, which extracts the delivery milestone details and publishes an event to the Confluent Kafka topic `logistics.shipment.status.v1`.
4. **ERP Update:** TIBCO consumes the event from Kafka and updates the core **ERP** system, marking the order status as "Delivered".
