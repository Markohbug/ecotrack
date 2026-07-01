'use client';

import { useState, useEffect, useRef } from 'react';
import { api } from '@/lib/api/client';

interface WasteReportStatus {
  id: string;
  ai_validation_status: 'PENDING' | 'VERIFIED' | 'FRAUDULENT';
  [key: string]: unknown;
}

interface UsePoll202Result {
  status: WasteReportStatus['ai_validation_status'] | 'IDLE' | 'POLLING';
  data: WasteReportStatus | null;
  error: string | null;
}

export function usePoll202(reportId: string | null): UsePoll202Result {
  const [result, setResult] = useState<UsePoll202Result>({
    status: 'IDLE',
    data: null,
    error: null,
  });
  const attemptRef = useRef(0);

  useEffect(() => {
    if (!reportId) return;

    let cancelled = false;
    attemptRef.current = 0;

    const poll = async () => {
      if (cancelled) return;

      setResult((prev) => ({ ...prev, status: 'POLLING' }));

      while (attemptRef.current < 15) {
        if (cancelled) return;

        try {
          const data: WasteReportStatus = await api.get(
            `/api/v1/reports/${reportId}`,
          );

          if (cancelled) return;

          if (data.ai_validation_status !== 'PENDING') {
            setResult({ status: data.ai_validation_status, data, error: null });
            return;
          }

          setResult((prev) => ({ ...prev, data }));
        } catch (err) {
          if (cancelled) return;
          setResult({
            status: 'FRAUDULENT',
            data: null,
            error: err instanceof Error ? err.message : 'Polling failed',
          });
          return;
        }

        attemptRef.current++;
        const delay = 1000 * Math.pow(1.5, attemptRef.current - 1);
        await new Promise((r) => setTimeout(r, Math.min(delay, 30_000)));
      }

      if (!cancelled) {
        setResult({ status: 'FRAUDULENT', data: null, error: 'Timed out' });
      }
    };

    poll();

    return () => {
      cancelled = true;
    };
  }, [reportId]);

  return result;
}
