-- Esquema de Cassandra: una tabla por cada consulta (RF-C1 a RF-C8)

CREATE KEYSPACE IF NOT EXISTS ciber_platform
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE ciber_platform;


-- RF-C1: tráfico de un dispositivo en un día
CREATE TABLE IF NOT EXISTS network_telemetry_by_device (
    mac_address      text,
    event_date       date,
    event_timestamp  timestamp,
    event_id         uuid,
    source_ip        inet,
    destination_ip   inet,
    source_port      int,
    destination_port int,
    protocol         text,
    bytes_sent       bigint,
    bytes_received   bigint,
    action           text,
    PRIMARY KEY ((mac_address, event_date), event_timestamp, event_id)
) WITH CLUSTERING ORDER BY (event_timestamp DESC, event_id ASC)
  AND default_time_to_live = 2592000   -- 30 días
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'DAYS', 'compaction_window_size': 1};


-- RF-C2: conexiones que recibe un servidor en un día
CREATE TABLE IF NOT EXISTS connections_by_destination (
    destination_ip   inet,
    event_date       date,
    event_timestamp  timestamp,
    event_id         uuid,
    mac_address      text,
    source_ip        inet,
    destination_port int,
    protocol         text,
    action           text,
    PRIMARY KEY ((destination_ip, event_date), event_timestamp, event_id)
) WITH CLUSTERING ORDER BY (event_timestamp DESC, event_id ASC)
  AND default_time_to_live = 2592000
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'DAYS', 'compaction_window_size': 1};


-- RF-C3: destinos distintos de un dispositivo en una ventana de 5 minutos
CREATE TABLE IF NOT EXISTS device_destinations_by_window (
    mac_address           text,
    window_start          timestamp,
    destination_ip        inet,
    last_seen             timestamp,
    last_destination_port int,
    PRIMARY KEY ((mac_address, window_start), destination_ip)
) WITH CLUSTERING ORDER BY (destination_ip ASC)
  AND default_time_to_live = 604800    -- 7 días
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'HOURS', 'compaction_window_size': 6};


-- RF-C4: logins de un usuario en un mes
CREATE TABLE IF NOT EXISTS login_events_by_user (
    username        text,
    event_month     text,
    event_timestamp timestamp,
    event_id        uuid,
    mac_address     text,
    source_ip       inet,
    target_system   text,
    auth_method     text,
    success         boolean,
    PRIMARY KEY ((username, event_month), event_timestamp, event_id)
) WITH CLUSTERING ORDER BY (event_timestamp DESC, event_id ASC)
  AND default_time_to_live = 31536000  -- 365 días
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'DAYS', 'compaction_window_size': 15};


-- RF-C5: logins fallidos desde una IP en un día
CREATE TABLE IF NOT EXISTS failed_logins_by_source_ip (
    source_ip       inet,
    event_date      date,
    event_timestamp timestamp,
    event_id        uuid,
    username        text,
    mac_address     text,
    target_system   text,
    failure_reason  text,
    PRIMARY KEY ((source_ip, event_date), event_timestamp, event_id)
) WITH CLUSTERING ORDER BY (event_timestamp DESC, event_id ASC)
  AND default_time_to_live = 7776000   -- 90 días
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'DAYS', 'compaction_window_size': 3};


-- RF-C6: alertas de un día
CREATE TABLE IF NOT EXISTS security_alerts_by_date (
    event_date      date,
    event_timestamp timestamp,
    alert_id        uuid,
    mac_address     text,
    alert_type      text,
    severity        text,
    source_ip       inet,
    destination_ip  inet,
    description     text,
    PRIMARY KEY ((event_date), event_timestamp, alert_id)
) WITH CLUSTERING ORDER BY (event_timestamp DESC, alert_id ASC)
  AND default_time_to_live = 31536000
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'DAYS', 'compaction_window_size': 15};


-- RF-C7: alertas de un día por severidad
CREATE TABLE IF NOT EXISTS alerts_by_severity_and_date (
    severity        text,
    event_date      date,
    event_timestamp timestamp,
    alert_id        uuid,
    mac_address     text,
    alert_type      text,
    source_ip       inet,
    destination_ip  inet,
    description     text,
    PRIMARY KEY ((severity, event_date), event_timestamp, alert_id)
) WITH CLUSTERING ORDER BY (event_timestamp DESC, alert_id ASC)
  AND default_time_to_live = 31536000
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'DAYS', 'compaction_window_size': 15};


-- RF-C8: alertas de un dispositivo en un mes
CREATE TABLE IF NOT EXISTS alerts_by_device (
    mac_address     text,
    event_month     text,
    event_timestamp timestamp,
    alert_id        uuid,
    alert_type      text,
    severity        text,
    source_ip       inet,
    destination_ip  inet,
    description     text,
    PRIMARY KEY ((mac_address, event_month), event_timestamp, alert_id)
) WITH CLUSTERING ORDER BY (event_timestamp DESC, alert_id ASC)
  AND default_time_to_live = 31536000
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'DAYS', 'compaction_window_size': 15};
