import { Routes } from '@angular/router';
import { DashboardComponent } from './pages/dashboard.component';
import { MachinesComponent } from './pages/machines.component';
import { MachineDetailComponent } from './pages/machine-detail.component';
import { AnomaliesComponent } from './pages/anomalies.component';
import { AnalyticsComponent } from './pages/analytics.component';
import { SettingsComponent } from './pages/settings.component';
export const routes:Routes=[{path:'',component:DashboardComponent},{path:'machines',component:MachinesComponent},{path:'machines/:id',component:MachineDetailComponent},{path:'anomalies',component:AnomaliesComponent},{path:'analytics',component:AnalyticsComponent},{path:'settings',component:SettingsComponent},{path:'**',redirectTo:''}];
