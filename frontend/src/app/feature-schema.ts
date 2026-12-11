export type Feature = {
  name: string;
  label: string;
  kind: 'number' | 'category';
  group: 'profile' | 'rating';
  required: boolean;
  options?: string[];
  min?: number;
  max?: number;
};

const rating = (name: string): Feature =>
  ({ name, label: name, kind: 'number', group: 'rating', required: true, min: 0, max: 5 });

// Exact names and order of the model's 22 raw inputs
export const FEATURES: Feature[] = [
  { name: 'Gender', label: 'Gender', kind: 'category', group: 'profile', required: true,
    options: ['Male', 'Female'] },
  { name: 'Customer Type', label: 'Customer Type', kind: 'category', group: 'profile',
    required: true, options: ['Loyal Customer', 'disloyal Customer'] },
  { name: 'Age', label: 'Age', kind: 'number', group: 'profile', required: true,
    min: 7, max: 100 },
  { name: 'Type of Travel', label: 'Type of Travel', kind: 'category', group: 'profile',
    required: true, options: ['Personal Travel', 'Business travel'] },
  { name: 'Class', label: 'Class', kind: 'category', group: 'profile', required: true,
    options: ['Eco', 'Eco Plus', 'Business'] },
  { name: 'Flight Distance', label: 'Flight Distance (miles)', kind: 'number',
    group: 'profile', required: true, min: 1, max: 6000 },
  rating('Inflight wifi service'),
  rating('Departure/Arrival time convenient'),
  rating('Ease of Online booking'),
  rating('Gate location'),
  rating('Food and drink'),
  rating('Online boarding'),
  rating('Seat comfort'),
  rating('Inflight entertainment'),
  rating('On-board service'),
  rating('Leg room service'),
  rating('Baggage handling'),
  rating('Checkin service'),
  rating('Inflight service'),
  rating('Cleanliness'),
  { name: 'Departure Delay in Minutes', label: 'Departure Delay (minutes)',
    kind: 'number', group: 'profile', required: true, min: 0, max: 2000 },
  { name: 'Arrival Delay in Minutes', label: 'Arrival Delay (minutes)',
    kind: 'number', group: 'profile', required: true, min: 0, max: 2000 },
];

const passenger = (
  profile: [string, string, number, string, string, number],
  ratings: number[],
  delays: [number, number]
): Record<string, string | number> => {
  const names = FEATURES.map((f) => f.name);
  const values = [...profile, ...ratings, ...delays];
  return Object.fromEntries(names.map((name, i) => [name, values[i]]));
};

// Real rows from data/train.csv, for quick demos
export const SAMPLES = [
  { label: 'Dissatisfied: personal trip', values: passenger(
    ['Female', 'Loyal Customer', 26, 'Personal Travel', 'Eco', 861],
    [2, 4, 2, 5, 5, 2, 5, 5, 5, 4, 4, 3, 5, 5], [0, 0]) },
  { label: 'Dissatisfied: business, delayed', values: passenger(
    ['Male', 'disloyal Customer', 25, 'Business travel', 'Business', 235],
    [3, 2, 3, 3, 1, 3, 1, 1, 1, 5, 3, 1, 4, 1], [1, 6]) },
  { label: 'Satisfied: business trip', values: passenger(
    ['Female', 'Loyal Customer', 26, 'Business travel', 'Business', 1142],
    [2, 2, 2, 2, 5, 5, 5, 5, 4, 3, 4, 4, 4, 5], [0, 0]) },
];
