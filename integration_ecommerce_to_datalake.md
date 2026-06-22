# High-Throughput Order Ingestion & Analytics Pipeline (ECommerce-to-OMS/DataLake)

This document outlines the architecture for processing high-velocity purchase requests coming from public-facing **E-Commerce Web and Mobile platforms** (source) into the internal **Order Management System (OMS)** and an analytical **Data Lake** (targets).

## 1. Executive Summary & Flow Name
* **Integration Flow Name:** `ECommerce Order Ingestion Engine`
* **Pattern:** Event-Driven Ingestion with Backpressure Control (Buffer-First Architecture)
* **Goal:** Buffer spikes in online shopping traffic (e.g., during sales events) using Kafka, ensuring zero dropped orders while updating inventory and analytical platforms asynchronously.

---

## 2. Technology Stack & Component Roles

| Component | Technology | Primary Role in the Middleware |
| :--- | :--- | :--- |
| **API Management** | **Apigee** | Acts as the public edge gateway. Manages spike arrest (traffic shaping), OAuth client credential validation, and exposes order submission endpoints. |
| **Event Streaming** | **Confluent Kafka** | The central shock absorber. Collects raw order events immediately, providing decoupling and backpressure protection. |
| **Orchestration / ESB** | **TIBCO BusinessWorks** | Consumes orders from Kafka, invokes internal Inventory SOAP services, validates payments, and posts transactions to the OMS. |
| **ETL / Data Integration** | **Informatica** | Runs micro-batch streaming pipelines to consume events from Kafka, structures them, and writes to the Cloud Data Lake. |
| **Batch File Transfer** | **IBM MFT** | Schedules and transfers end-of-day catalog files and pricing indices from the internal ERP to external CDN cache targets. |

---

## 3. High-Level Architecture Diagram

```mermaid
graph TD
    subgraph Source [Public Apps]
        Mobile[Mobile Application]
        Web[Web Browser App]
    end

    subgraph Middleware [Integration Platform Middleware]
        Apigee[Apigee Edge]
        Kafka{Confluent Kafka}
        TIBCO[TIBCO Consumer Group]
        Informatica[Informatica IICS]
    end

    subgraph Targets [Backend Systems]
        OMS[Order Management System]
        DataLake[(Analytical Data Lake)]
    end

    %% Flow lines
    Mobile & Web -->|Submit Order JSON| Apigee
    Apigee -->|Proxy & Ingest| Kafka
    Kafka -->|Reliable Event Stream| TIBCO
    Kafka -->|Micro-batch Stream| Informatica
    TIBCO -->|Create Order SOAP/REST| OMS
    Informatica -->|Parquet Load| DataLake
```

---

## 4. Detailed Integration Flows

### Order Submission and Fulfillment
1. **Trigger:** A customer clicks "Place Order" on the mobile or web app.
2. **Ingress (Apigee):** Apigee intercepts the request, runs a threat-protection policy, checks the customer authorization token, and routes the request.
3. **Queueing (Kafka):** Instead of waiting for the ERP/OMS backend to reply, Apigee directly publishes the order message to the Confluent Kafka topic `ecommerce.orders.placed.v1` and replies to the customer with an "Order Received" HTTP 202 status.
4. **Processing & Orchestration (TIBCO):** A pool of TIBCO workers consumes messages from the Kafka topic. TIBCO:
   * Checks real-time stock levels.
   * Performs credit card settlement checks.
   * Pushes the validated order record into the target **OMS**.
5. **Analytics (Informatica):** Parallel to TIBCO, Informatica extracts payloads from the same Kafka topic, enriches the transactional data with customer metadata, and stores it in the **Data Lake** for Business Intelligence reports.
