import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, catchError } from 'rxjs';

export interface Change {
  feature: string;
  kind: 'rating' | 'delay';
  from: number;
  to: number;
  from_label: string;
  to_label: string;
  increase: number;
  satisfied_probability: number;
}

export interface CounterfactualResponse {
  status: 'found' | 'found_combination' | 'already_satisfied' | 'no_change_found';
  changes: Change[];
}

export interface FeatureImpact {
  feature: string;
  kind: 'rating' | 'delay';
  from_label: string;
  to_label: string;
  satisfied_probability: number;
  uplift: number;
  flips: boolean;
}

export interface PredictionResponse {
  prediction: string | number;
  label?: string;
  task: string;
  probabilities?: number[];
  satisfied_probability?: number;
  disclaimer?: string;
  counterfactual?: CounterfactualResponse;
  feature_impact?: FeatureImpact[];
}

export interface GroupFeatureInsight {
  feature: string;
  flip_rate: number;
  best_fix_share: number;
  avg_uplift: number;
  median_increase: number | null;
}

export interface GroupInsight {
  group: string;
  dissatisfied: number;
  fixable_single_change: number;
  features: GroupFeatureInsight[];
}

export interface InsightsResponse {
  generated: string;
  model: { accuracy: number; f1: number; test_passengers: number };
  predicted_dissatisfied: number;
  groups: GroupInsight[];
}

@Injectable({ providedIn: 'root' })
export class PredictionService {
  private http = inject(HttpClient);

  predict(payload: Record<string, string | number>): Observable<PredictionResponse> {
    return this.http.post<PredictionResponse>('/api/predict', payload);
  }

  /** Dataset-wide insights from the API, or the bundled static copy. */
  insights(): Observable<InsightsResponse> {
    return this.http.get<InsightsResponse>('/api/insights').pipe(
      catchError(() => this.http.get<InsightsResponse>('insights.json'))
    );
  }
}
