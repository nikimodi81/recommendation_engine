# Customer 360 & Order Fulfillment Synchronization (Salesforce-to-SAP)

This document details the architecture and data flow for syncing Customer Accounts and Won Opportunities from **Salesforce CRM** (source) to **SAP ERP** and legacy on-premises databases (targets).

## 1. Executive Summary & Flow Name
* **Integration Flow Name:** `Salesforce-to-SAP Account and Order Provisioning`
* **Pattern:** Real-time API Orchestration & Downstream Event Decoupling
* **Goal:** Ensure customer profile updates and closed-won opportunities in Salesforce instantly trigger business partner creation and order provisioning in SAP ERP, while updating history databases.

---

## 2. Technology Stack & Component Roles

| Component | Technology | Primary Role in the Middleware |
| :--- | :--- | :--- |
| **API Management** | **Apigee** | Receives Salesforce Outbound Messages/Webhooks. Performs IP whitelisting, OAuth2 verification, and schema validation. |
| **Orchestration / ESB** | **TIBCO BusinessWorks** | Orchestrates the sync. Calls SAP BAPIs/RFCs, aggregates responses, performs protocol transformation (JSON to SOAP/RFC), and manages transactional integrity. |
| **Event Streaming** | **Confluent Kafka** | Captures provisioning success/failure events for downstream auditing and historical data pipelines. |
| **Batch File Transfer** | **IBM MFT** | Handles daily bulk reconciliation exports of customer tables from Salesforce (via ETL extracts) to legacy servers. |
| **ETL / Data Integration** | **Informatica** | Runs overnight runs to sync bulk historical logs and analytical dimensions from Salesforce to backup databases. |

---

## 3. High-Level Architecture Diagram

```mermaid
graph TD
    subgraph Source [Salesforce CRM]
        SF_Webhook[Salesforce Webhook / Outbound Message]
    end

    subgraph Middleware [Integration Platform Middleware]
        Apigee[Apigee API Gateway]
        TIBCO[TIBCO BusinessWorks]
        Kafka{Confluent Kafka}
        Informatica[Informatica ETL]
    end

    subgraph Targets [Target Systems]
        SAP[SAP ERP System]
        LegacyDB[(Legacy Audit Database)]
    end

    %% Flow lines
    SF_Webhook -->|HTTPS Webhook| Apigee
    Apigee -->|Secure REST| TIBCO
    TIBCO -->|RFC / BAPI Call| SAP
    TIBCO -->|Publish Status Event| Kafka
    Kafka -->|Stream Events| Informatica
    Informatica -->|Upsert Logs| LegacyDB
```

---

## 4. Detailed Integration Flows

### Real-Time Provisioning Flow (Opportunity Won)
1. **Trigger:** An agent marks an opportunity as "Closed-Won" in Salesforce. Salesforce triggers an HTTPS outbound webhook containing the payload.
2. **Gateway Entry:** **Apigee** validates the incoming webhook token, decrypts payload fields if necessary, and forwards the JSON to **TIBCO**.
3. **Orchestration:** 
   * **TIBCO** checks if the customer exists in SAP. If not, it calls the SAP Customer Creation BAPI.
   * Once the customer record is verified/created, TIBCO calls the SAP Sales Order creation RFC.
4. **Publish to Queue:** After SAP confirms creation, TIBCO publishes a success payload to the Confluent Kafka topic `crm.salesforce.provisioning-status`.
5. **Downstream Logging:** **Informatica** reads the Kafka topic in real-time and logs the complete audit trail into the **Legacy Audit Database** for compliance.
