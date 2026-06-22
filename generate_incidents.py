import pandas as pd
from datetime import datetime, timedelta
import random
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

random.seed(100)

# Technologies
technologies = ["Azure AKS", "Apigee", "Confluent Kafka", "Tibco ESB", "Informatica", "SQL Server", "IBM MFT sterling"]

# Exchanges and their half-flows/pipelines
exchanges = {
    "Order-Placement-Exchange": [
        {"tech": "Apigee", "flow": "API-Gateway-Ingress", "desc": "Ingest customer orders from web storefront"},
        {"tech": "Confluent Kafka", "flow": "Kafka-Order-Topic", "desc": "Publish orders to 'order.ingress.v1' topic"},
        {"tech": "Tibco ESB", "flow": "Tibco-Order-Router", "desc": "Route and transform order details for backend systems"},
        {"tech": "SQL Server", "flow": "SQL-OrderDB-Write", "desc": "Write order details to OrderManagement database"}
    ],
    "Inventory-Sync-Exchange": [
        {"tech": "IBM MFT sterling", "flow": "MFT-Warehouse-Ingest", "desc": "Transfer inventory CSV files from central warehouse"},
        {"tech": "Informatica", "flow": "Infa-Inv-ETL-Job", "desc": "Parse, validate, and load inventory data to staging"},
        {"tech": "SQL Server", "flow": "SQL-Staging-Upsert", "desc": "Update master inventory tables using stored procedures"}
    ],
    "Sales-Posting-Exchange": [
        {"tech": "Confluent Kafka", "flow": "Kafka-POS-Events", "desc": "Consume POS transactions from retail stores"},
        {"tech": "Tibco ESB", "flow": "Tibco-Sales-Processor", "desc": "Aggregate sales details and format for ERP posting"},
        {"tech": "Informatica", "flow": "Infa-Nightly-ERP-Sync", "desc": "Batch post aggregated sales transactions to SAP ERP"}
    ],
    "Price-Update-Exchange": [
        {"tech": "Azure AKS", "flow": "AKS-Price-Service", "desc": "Price calculation microservice hosting"},
        {"tech": "Apigee", "flow": "Apigee-Price-Dist-API", "desc": "Distribute updated price catalogs to store registers"},
        {"tech": "Confluent Kafka", "flow": "Kafka-Price-Broadcast", "desc": "Broadcast catalog update events to store queues"}
    ],
    "Supplier-ASN-Exchange": [
        {"tech": "IBM MFT sterling", "flow": "MFT-ASN-File-Receive", "desc": "Receive Advanced Shipping Notices (ASN) from suppliers via SFTP"},
        {"tech": "Tibco ESB", "flow": "Tibco-ASN-Parser", "desc": "Parse EDI 856 files and validate schema"},
        {"tech": "SQL Server", "flow": "SQL-ASN-Insert", "desc": "Log shipping notice records to WMS pre-receipt tables"}
    ]
}

assignment_groups = {
    "Azure AKS": "AKS-Platform-Ops",
    "Apigee": "Apigee-Gateway-Support",
    "Confluent Kafka": "Kafka-Admin-Team",
    "Tibco ESB": "Tibco-Middleware-Ops",
    "Informatica": "ETL-Informatica-DevOps",
    "SQL Server": "Database-DBA-Team",
    "IBM MFT sterling": "MFT-Sterling-Support"
}

group_members = {
    "AKS-Platform-Ops": ["Alex Mercer", "Bill Gates"],
    "Apigee-Gateway-Support": ["Chris Evans", "Diana Prince"],
    "Kafka-Admin-Team": ["Ethan Hunt", "Fiona Gallagher"],
    "Tibco-Middleware-Ops": ["George Clooney", "Hannah Abbott"],
    "ETL-Informatica-DevOps": ["Ian Malcolm", "Julia Roberts"],
    "Database-DBA-Team": ["Kevin Bacon", "Laura Croft"],
    "MFT-Sterling-Support": ["Michael Scott", "Nancy Drew"]
}

priorities = ["1 - Critical", "2 - High", "3 - Moderate", "4 - Low"]
statuses = ["Closed", "Resolved", "In Progress", "On Hold", "New"]

# Scenario generators
elk_templates = [
    {
        "short_desc": "ELK Alert: {exchange} failed on {half_flow} ({tech})",
        "notes": "ELK Alert: Logstash parsed error for Exchange ID {exch_id}. Failed at half flow '{half_flow}' using {tech}. Error: Connection reset by peer during transport.",
        "resolution": "Checked {tech} connectivity and restarted the integration flow service. Re-triggered the failed Exchange ID {exch_id} from Kibana dashboard. Flow successfully re-processed."
    },
    {
        "short_desc": "ELK Alert: {exchange} failed on {half_flow} ({tech}) - Timeout occurred",
        "notes": "ELK Alert: {exchange} experienced latency above threshold on half flow '{half_flow}' ({tech}). Timeout of 15000ms reached while connecting to destination endpoint.",
        "resolution": "Verified endpoint network route. Checked Apigee API gateway proxy policies and increased request timeout threshold. Flow re-run successfully."
    },
    {
        "short_desc": "ELK Alert: {exchange} failed on {half_flow} ({tech}) - File validation failed",
        "notes": "ELK Alert: Schema verification failed for Exchange ID {exch_id} at '{half_flow}' ({tech}). Expected numeric type, received null/blank value on row {row_num}.",
        "resolution": "Located file {file_name} on server. Manually corrected row {row_num} containing formatting anomalies, uploaded to reprocessing folder, and re-triggered MFT transfer."
    },
    {
        "short_desc": "ELK Alert: {exchange} failed on {half_flow} ({tech}) - Lock timeout",
        "notes": "ELK Alert: Stored procedure execution blocked at half flow '{half_flow}' ({tech}). SQL Server error: Transaction was deadlocked on lock resources with another process.",
        "resolution": "Identified blocking session ID {session_id} on database. Terminated the blocking transaction and executed DB index rebuild. Replayed the failed message in the pipeline."
    },
    {
        "short_desc": "ELK Alert: {exchange} failed on {half_flow} ({tech}) - Partition backlog",
        "notes": "ELK Alert: Consumer group lag exceeded SLA of 10,000 messages on {exchange} half flow '{half_flow}' ({tech}) topic '{topic}'.",
        "resolution": "Scaled up consumer count by adding additional processing groups / pods on AKS to increase consumer throughput. Lag returned to normal. Replay not required."
    }
]

platform_templates = [
    {
        "tech": "Azure AKS",
        "short_desc": "Platform Alert: Azure AKS node CPU usage exceeds 90%",
        "notes": "CPU utilization on node pool {node_pool} reached 93% for over 10 minutes. Pricing microservice pods experiencing CPU throttling.",
        "resolution": "Configured horizontal pod autoscaler (HPA) to scale deployment replicas from 3 to 10. Added a new virtual machine to the Azure AKS system node pool."
    },
    {
        "tech": "Confluent Kafka",
        "short_desc": "Platform Alert: Kafka broker disk usage reached critical limit (95%)",
        "notes": "Broker ID {broker_id} disk space on mount /var/lib/kafka/data reached 96%. Retention policies failing to free up space.",
        "resolution": "Manually altered retention time policy on 'pos-transactions-raw' topic from 7 days to 3 days to trigger cleanup. Cleaned up unused log segments."
    },
    {
        "tech": "SQL Server",
        "short_desc": "Platform Alert: SQL Server Database Transaction Log Full",
        "notes": "Database 'OrderManagement' transaction log is 99.8% full. Direct writes to database failing with Error 9002.",
        "resolution": "Performed a manual transaction log backup to clear active logs, and shrank the log file size to reclaim unused space. Scheduled more frequent automated log backups."
    },
    {
        "tech": "Apigee",
        "short_desc": "Platform Alert: Apigee Router Memory Leak Detected",
        "notes": "Apigee router pod memory usage rising steadily. JVM Heap usage exceeded 92% of allocated RAM.",
        "resolution": "Executed a rolling restart of Apigee router nodes. Dynamic memory garbage collection settings optimized in system config."
    },
    {
        "tech": "Tibco ESB",
        "short_desc": "Platform Alert: Tibco Engine thread pool exhaustion",
        "notes": "Tibco BusinessWorks container thread pool depleted. Request queue backing up, rejecting new inbound exchanges.",
        "resolution": "Increased max processing engine threads from 50 to 120 in bwengine.tra configurations, and restarted the container instances."
    },
    {
        "tech": "Informatica",
        "short_desc": "Platform Alert: Informatica Integration Service Disk Space Low",
        "notes": "Disk space on Informatica cache directories /opt/informatica/infa_shared/Cache is at 94% due to large scratch lookup files.",
        "resolution": "Purged old workflow cache files and log archives older than 14 days to free up 150GB of disk space."
    },
    {
        "tech": "IBM MFT sterling",
        "short_desc": "Platform Alert: MFT Sterling Control Center connection failure",
        "notes": "MFT Sterling Secure Proxy lost connection to the Control Center. File transfer status monitoring is offline.",
        "resolution": "Restarted the MFT Sterling Secure Proxy daemon and verified firewall port 1363 rules. Connection re-established."
    }
]

data = []
start_date = datetime.now() - timedelta(days=60)

for i in range(1, 101):
    inc_num = f"INC{2000000 + i}"
    
    # Decide if it's an ELK Exchange failure (75% chance) or Platform Ticket (25% chance)
    is_elk = random.random() < 0.75
    
    if is_elk:
        # Pick a random exchange
        exchange_name = random.choice(list(exchanges.keys()))
        half_flow_info = random.choice(exchanges[exchange_name])
        
        tech = half_flow_info["tech"]
        half_flow = half_flow_info["flow"]
        
        # Fill template variables
        exch_id = f"EX-{random.randint(100000, 999999)}"
        row_num = random.randint(2, 5000)
        file_name = f"{exchange_name.lower()}_{datetime.now().strftime('%Y%m%d')}_{random.randint(100,999)}.dat"
        session_id = random.randint(50, 250)
        topic = f"retail.{exchange_name.split('-')[0].lower()}.events"
        
        template = random.choice(elk_templates)
        
        short_desc = template["short_desc"].format(
            exchange=exchange_name, half_flow=half_flow, tech=tech
        )
        notes = template["notes"].format(
            exchange=exchange_name, half_flow=half_flow, tech=tech,
            exch_id=exch_id, row_num=row_num, file_name=file_name,
            session_id=session_id, topic=topic
        )
        resolution = template["resolution"].format(
            exchange=exchange_name, half_flow=half_flow, tech=tech,
            exch_id=exch_id, row_num=row_num, file_name=file_name,
            session_id=session_id, topic=topic
        )
        
        service_affected = f"{exchange_name} ({tech})"
        
    else:
        # Platform alert
        template = random.choice(platform_templates)
        tech = template["tech"]
        
        # Variables
        node_pool = f"aks-user-np-{random.randint(1,3)}"
        broker_id = random.randint(1, 5)
        
        short_desc = template["short_desc"].format(node_pool=node_pool, broker_id=broker_id)
        notes = template["notes"].format(node_pool=node_pool, broker_id=broker_id)
        resolution = template["resolution"].format(node_pool=node_pool, broker_id=broker_id)
        
        service_affected = f"Platform Support ({tech})"
        
    group = assignment_groups[tech]
    
    priority = random.choice(priorities)
    status = random.choice(statuses)
    
    assigned_to = random.choice(group_members[group]) if status not in ["New"] else ""
    
    # Timestamps
    created_date = start_date + timedelta(days=random.randint(0, 58), hours=random.randint(0, 23), minutes=random.randint(0, 59))
    
    if status in ["Resolved", "Closed"]:
        resolved_date = created_date + timedelta(hours=random.randint(1, 72), minutes=random.randint(0, 59))
        notes_full = f"Root Cause / Issue:\n{notes}\n\nResolution Steps / RCA:\n{resolution}"
    else:
        resolved_date = None
        notes_full = f"Root Cause / Issue:\n{notes}"
        
    data.append({
        "Incident Number": inc_num,
        "Service": service_affected,
        "Priority": priority,
        "Status": status,
        "Assignment Group": group,
        "Assigned To": assigned_to,
        "Created Date": created_date.strftime("%Y-%m-%d %H:%M:%S"),
        "Resolved Date": resolved_date.strftime("%Y-%m-%d %H:%M:%S") if resolved_date else "",
        "Short Description": short_desc,
        "Notes/Root Cause": notes_full
    })

df = pd.DataFrame(data)

# Save to Excel
file_path = "servicenow_incidents_export.xlsx"
df.to_excel(file_path, index=False)

# Stylize using openpyxl
wb = openpyxl.load_workbook(file_path)
ws = wb.active
ws.title = "ServiceNow Export"

header_fill = PatternFill(start_color="1F2F3F", end_color="1F2F3F", fill_type="solid")  # ServiceNow Dark Navy
header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
cell_font = Font(name="Segoe UI", size=10)
thin_side = Side(border_style="thin", color="D3D3D3")
cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

# Apply header styles
for col_idx in range(1, len(df.columns) + 1):
    cell = ws.cell(row=1, column=col_idx)
    cell.fill = header_fill
    cell.font = header_font
    cell.alignment = Alignment(horizontal="left", vertical="center")
    cell.border = cell_border

# Style data rows and highlight priorities
p1_fill = PatternFill(start_color="FFD2D2", end_color="FFD2D2", fill_type="solid")  # Light red for P1
p2_fill = PatternFill(start_color="FFE4C4", end_color="FFE4C4", fill_type="solid")  # Light orange for P2

for row_idx in range(2, len(df) + 2):
    priority_val = ws.cell(row=row_idx, column=3).value
    
    for col_idx in range(1, len(df.columns) + 1):
        cell = ws.cell(row=row_idx, column=col_idx)
        cell.font = cell_font
        cell.border = cell_border
        cell.alignment = Alignment(vertical="top", wrap_text=True if col_idx in [9, 10] else False)
        
        # Color highlight priorities
        if priority_val == "1 - Critical":
            cell.fill = p1_fill
        elif priority_val == "2 - High":
            cell.fill = p2_fill

# Adjust column widths
for col in ws.columns:
    col_letter = get_column_letter(col[0].column)
    if col[0].column in [9, 10]:
        ws.column_dimensions[col_letter].width = 50
    else:
        max_len = 0
        for cell in col:
            val_str = str(cell.value or "")
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

wb.save(file_path)
print(f"100 incidents generated successfully and saved to {file_path}")
