import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Anomaly, Machine, Measurement, ModelInfo, Summary } from './models';

@Injectable({providedIn:'root'})
export class ApiService {
  private http=inject(HttpClient); private base='/api';
  summary():Observable<Summary>{return this.http.get<Summary>(`${this.base}/dashboard/summary`)}
  machines(q=''):Observable<Machine[]>{let p=new HttpParams().set('limit','200');if(q)p=p.set('q',q);return this.http.get<Machine[]>(`${this.base}/machines`,{params:p})}
  machine(id:number):Observable<Machine>{return this.http.get<Machine>(`${this.base}/machines/${id}`)}
  createMachine(m:Partial<Machine>):Observable<Machine>{return this.http.post<Machine>(`${this.base}/machines`,m)}
  updateMachine(id:number,m:Partial<Machine>):Observable<Machine>{return this.http.put<Machine>(`${this.base}/machines/${id}`,m)}
  deleteMachine(id:number):Observable<void>{return this.http.delete<void>(`${this.base}/machines/${id}`)}
  measurements(machineId?:number,limit=100,start?:string,end?:string):Observable<Measurement[]>{let p=new HttpParams().set('limit',String(limit));if(machineId)p=p.set('machine_id',String(machineId));if(start)p=p.set('start',start);if(end)p=p.set('end',end);return this.http.get<Measurement[]>(`${this.base}/measurements`,{params:p})}
  anomalies(filters:Record<string,string>={}):Observable<Anomaly[]>{let p=new HttpParams().set('limit','200');for(const [k,v] of Object.entries(filters))if(v)p=p.set(k,v);return this.http.get<Anomaly[]>(`${this.base}/anomalies`,{params:p})}
  acknowledge(id:number):Observable<Anomaly>{return this.http.patch<Anomaly>(`${this.base}/anomalies/${id}/acknowledge`,{})}
  modelInfo():Observable<ModelInfo>{return this.http.get<ModelInfo>(`${this.base}/ml/model-info`)}
  simulationStatus():Observable<{running:boolean}>{return this.http.get<{running:boolean}>(`${this.base}/simulation/status`)}
  simulation(start:boolean):Observable<{running:boolean}>{return this.http.post<{running:boolean}>(`${this.base}/simulation/${start?'start':'stop'}`,{})}
  retrain():Observable<unknown>{return this.http.post(`${this.base}/ml/retrain`,{})}
}
