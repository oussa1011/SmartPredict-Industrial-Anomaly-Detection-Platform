export type MachineStatus = 'RUNNING'|'WARNING'|'STOPPED'|'MAINTENANCE';
export type Severity = 'LOW'|'MEDIUM'|'HIGH'|'CRITICAL';
export interface Machine { id:number; name:string; machine_code:string; machine_type:string; location:string; status:MachineStatus; installation_date:string; created_at:string; last_measurement?:string|null; anomaly_count?:number; }
export interface Measurement { id:number; machine_id:number; temperature:number; vibration:number; pressure:number; rotational_speed:number; energy_consumption:number; timestamp:string; is_anomaly:boolean; anomaly_score:number|null; }
export interface Anomaly { id:number; machine_id:number; measurement_id:number; anomaly_score:number; severity:Severity; description:string; detected_at:string; acknowledged:boolean; acknowledged_at:string|null; measurement:Measurement|null; }
export interface Summary { total_machines:number; running_machines:number; machines_attention:number; total_anomalies:number; critical_anomalies:number; detection_rate:number; status_counts:Record<string,number>; severity_counts:Record<string,number>; recent_anomalies:Anomaly[]; latest_measurements:Measurement[]; }
export interface ModelInfo { model_name:string; model_version:string; algorithm:string; training_date:string|null; training_samples:number; evaluation_metrics:Record<string,unknown>; loaded:boolean; }
