import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ApiService } from './api.service';

describe('ApiService', () => {
  let api: ApiService;
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({providers:[ApiService,provideHttpClient(),provideHttpClientTesting()]});
    api=TestBed.inject(ApiService);http=TestBed.inject(HttpTestingController);
  });
  afterEach(()=>http.verify());
  it('loads dashboard values from the API',()=>{
    api.summary().subscribe(result=>expect(result.total_machines).toBe(5));
    const request=http.expectOne('/api/dashboard/summary');
    expect(request.request.method).toBe('GET');
    request.flush({total_machines:5,running_machines:4,machines_attention:1,total_anomalies:2,critical_anomalies:0,detection_rate:1,status_counts:{},severity_counts:{},recent_anomalies:[],latest_measurements:[]});
  });
  it('posts simulation start and stop controls',()=>{
    api.simulation(true).subscribe(result=>expect(result.running).toBeTrue());
    http.expectOne(r=>r.url==='/api/simulation/start'&&r.method==='POST').flush({running:true});
  });
});
