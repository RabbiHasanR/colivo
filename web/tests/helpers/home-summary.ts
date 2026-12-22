import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';

/** Typed API bodies for Home's summary (Phase 4, group 13). */
export type HomeSummary = components['schemas']['HomeSummaryOut'];

/** A new home's summary, everything at ৳0, with any field changed. */
export function homeSummary(fields: Partial<HomeSummary> = {}): HomeSummary {
  return {
    home_fund: { total: '0.00', holders: [] },
    cost_per_meal: null,
    billable_meals: '0',
    groceries: '0.00',
    i_paid: { total: '0.00', fund: '0.00', pocket: '0.00', waiting: '0.00' },
    bills_to_pay: '0.00',
    ...fields,
  };
}

/** `GET /home/summary` answers `summary`. */
export function homeSummaryApi(summary: HomeSummary) {
  return http.get('*/api/v1/home/summary', () =>
    HttpResponse.json({
      success: true,
      message: 'Home summary',
      data: summary,
    }),
  );
}
