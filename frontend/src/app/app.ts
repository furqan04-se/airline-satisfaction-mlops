import { Component, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { FEATURES, Feature, SAMPLES } from './feature-schema';
import {
  InsightsResponse,
  PredictionResponse,
  PredictionService,
} from './prediction.service';

type FormValue = string | number | null;

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  readonly ratingSteps = [0, 1, 2, 3, 4, 5];
  readonly samples = SAMPLES;
  readonly profileFields = FEATURES.filter((f) => f.group === 'profile');
  readonly ratingFields = FEATURES.filter((f) => f.group === 'rating');
  readonly deployedStatic = !['localhost', '127.0.0.1']
    .includes(window.location.hostname);

  values: Record<string, FormValue> = {};
  loading = signal(false);
  error = signal('');
  ageError = signal('');
  result = signal<PredictionResponse | null>(null);
  insights = signal<InsightsResponse | null>(null);
  selectedGroup = signal('All passengers');

  readonly satisfiedPct = computed(() => {
    const r = this.result();
    if (!r) return 0;
    return r.satisfied_probability ?? r.probabilities?.[1] ?? 0;
  });
  readonly isSatisfied = computed(() => {
    const r = this.result();
    return r?.prediction === 1 || r?.prediction === '1';
  });
  readonly activeGroup = computed(() =>
    this.insights()?.groups.find((g) => g.group === this.selectedGroup()) ?? null
  );
  readonly maxGroupRate = computed(() =>
    Math.max(0.01, ...(this.activeGroup()?.features.map((f) => f.flip_rate) ?? [0]))
  );

  private api = inject(PredictionService);

  constructor() {
    this.reset();
    this.api.insights().subscribe({
      next: (data) => this.insights.set(data),
      error: () => this.insights.set(null),
    });
  }

  reset() {
    for (const field of FEATURES) this.values[field.name] = null;
    this.result.set(null);
    this.error.set('');
    this.ageError.set('');
  }

  loadSample(index: number) {
    this.reset();
    Object.assign(this.values, this.samples[index].values);
  }

  setRating(field: Feature, value: number) {
    this.values[field.name] = value;
  }

  validateAge() {
    const value = this.values['Age'];
    if (value === null || value === '') {
      this.ageError.set('');
      return;
    }
    const age = Number(value);
    this.ageError.set(
      Number.isFinite(age) && age < 7
        ? 'Age is not suitable. The minimum age is 7.'
        : ''
    );
  }

  barWidth(value: number, max = 1) {
    return `${Math.max(0, Math.min(1, value / max)) * 100}%`;
  }

  submit() {
    this.error.set('');
    this.result.set(null);
    this.validateAge();
    if (this.ageError()) {
      this.error.set(this.ageError());
      return;
    }
    if (this.deployedStatic) {
      this.error.set('Static GitHub Pages demo: start Angular + Flask locally for predictions.');
      return;
    }
    const payload: Record<string, string | number> = {};
    for (const field of FEATURES) {
      const value = this.values[field.name];
      if (value === null || value === '') {
        this.error.set(`Enter a value for ${field.label}`);
        return;
      }
      if (field.kind === 'number') {
        const numeric = Number(value);
        if (!Number.isFinite(numeric)) {
          this.error.set(`Invalid number for ${field.label}`);
          return;
        }
        if ((field.min !== undefined && numeric < field.min) ||
            (field.max !== undefined && numeric > field.max)) {
          this.error.set(`Out-of-range value for ${field.label}`);
          return;
        }
        payload[field.name] = numeric;
      } else {
        payload[field.name] = String(value);
      }
    }
    this.loading.set(true);
    this.api.predict(payload).subscribe({
      next: (r) => {
        this.result.set(r);
        this.selectedGroup.set(`${payload['Type of Travel']} · ${payload['Customer Type']}`);
        this.loading.set(false);
        setTimeout(() =>
          document.getElementById('result')?.scrollIntoView({ behavior: 'smooth' }));
      },
      error: (err) => {
        this.error.set(`API error ${err.status || ''}: ` +
          (err.error?.error || err.message || 'Check Flask terminal'));
        this.loading.set(false);
      },
    });
  }
}
