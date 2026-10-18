/**
 * Opt-in options for unsafe endpoints that require an explicit JSON request.
 * Uploads, FormData and object-storage calls intentionally do not use these.
 */
export const EMPTY_JSON_REQUEST_OPTIONS = {
  body: {},
  headers: { 'Content-Type': 'application/json' },
} as const;

export const JSON_REQUEST_OPTIONS = {
  headers: { 'Content-Type': 'application/json' },
} as const;
