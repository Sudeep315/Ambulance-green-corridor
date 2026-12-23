# Database Entity-Relationship (ER) Diagram

All 10 tables are defined in `database/models.py` using SQLAlchemy 2.x (SQLite by default for zero-config local execution, PostgreSQL 16 in Docker Compose).

```mermaid
erDiagram
    USERS {
        int id PK
        string username UK
        string email UK
        string role
        string password_hash
    }
    JUNCTIONS {
        int id PK
        string code UK
        string name
        int corridor_order
        float latitude
        float longitude
        string current_phase
        string network_status
    }
    AMBULANCES {
        int id PK
        string ambulance_code UK
        int priority_level
        string current_lane
        float speed_kmh
        float eta_seconds
        string status
    }
    CORRIDOR_SESSIONS {
        int id PK
        string corridor_code UK
        int ambulance_id FK
        string status
        float baseline_travel_sec
        float actual_travel_sec
        float delay_saved_sec
    }
    EMERGENCY_EVENTS {
        int id PK
        string event_code UK
        int ambulance_id FK
        int junction_id FK
        int corridor_session_id FK
        string detection_source
        float confidence
        float siren_score
        string interrupt_state
    }
    TRAFFIC_SIGNALS {
        int id PK
        int junction_id FK
        string phase
        string ns_light
        string ew_light
        string os_state
    }
    TRAFFIC_METRICS {
        int id PK
        int junction_id FK
        string policy_mode
        float avg_density
        float avg_wait_time_sec
        float throughput_vph
    }
    MQTT_LOGS {
        int id PK
        string topic
        string direction
        int qos
        string sender_node
        string status
    }
    SIMULATION_SESSIONS {
        int id PK
        string session_key UK
        string backend_engine
        string control_policy
        string status
    }
    SYSTEM_ALERTS {
        int id PK
        string severity
        string category
        string title
        bool acknowledged
    }

    JUNCTIONS ||--o{ TRAFFIC_SIGNALS : logs
    JUNCTIONS ||--o{ EMERGENCY_EVENTS : detects
    JUNCTIONS ||--o{ TRAFFIC_METRICS : records
    AMBULANCES ||--o{ EMERGENCY_EVENTS : triggers
    AMBULANCES ||--o{ CORRIDOR_SESSIONS : receives
    CORRIDOR_SESSIONS ||--o{ EMERGENCY_EVENTS : groups
```
