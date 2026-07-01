'use client';

import { useState, useRef, useCallback } from 'react';
import { api } from '@/lib/api/client';
import { useGeolocation } from '@/lib/hooks/useGeolocation';
import { usePoll202 } from '@/lib/hooks/usePoll202';
import { useAuth } from '@/lib/context/AuthContext';

type Stage = 'idle' | 'capturing' | 'uploading' | 'verifying' | 'done' | 'error';

export default function ReportWastePage() {
  const { user } = useAuth();
  const { coords, error: geoError, loading: geoLoading, refresh: refreshGeo } = useGeolocation();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [stage, setStage] = useState<Stage>('idle');
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [reportId, setReportId] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const pollResult = usePoll202(reportId);

  const handleCapture = useCallback(() => {
    setSubmitError(null);
    refreshGeo();
    fileInputRef.current?.click();
  }, [refreshGeo]);

  const handleFileSelected = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setSelectedFile(file);
    setImagePreview(URL.createObjectURL(file));
    setStage('capturing');

    if (!coords) {
      refreshGeo();
    }

    await submitReport(file);
  }, [coords, refreshGeo]);

  const submitReport = async (file: File) => {
    setStage('uploading');
    setSubmitError(null);

    let lat = coords?.latitude;
    let lng = coords?.longitude;

    if (lat === undefined || lng === undefined) {
      try {
        const pos = await new Promise<GeolocationPosition>((resolve, reject) =>
          navigator.geolocation.getCurrentPosition(resolve, reject, {
            enableHighAccuracy: true,
            timeout: 10_000,
          }),
        );
        lat = pos.coords.latitude;
        lng = pos.coords.longitude;
      } catch {
        setSubmitError('Could not get GPS location. Please enable location services.');
        setStage('idle');
        return;
      }
    }

    let imageUrl = '';
    if (file) {
      const formData = new FormData();
      formData.append('file', file);
      try {
        const uploadResult = await api.post<{ url: string }>('/api/v1/uploads', formData);
        imageUrl = uploadResult.url;
      } catch (err) {
        console.warn('Image upload failed, proceeding without it:', err);
      }
    }

    try {
      const result = await api.post<{ id: string }>('/api/v1/reports', {
        latitude: lat,
        longitude: lng,
        waste_type: 'MIXED',
        image_urls: imageUrl ? [imageUrl] : [],
        address: null,
      });

      setReportId(result.id);
      setStage('verifying');
    } catch (err: any) {
      setSubmitError(err.detail || 'Failed to submit report');
      setStage('error');
    }
  };

  const resetForm = () => {
    setStage('idle');
    setImagePreview(null);
    setReportId(null);
    setSubmitError(null);
    setSelectedFile(null);
  };

  const statusFromPoll =
    pollResult.status === 'VERIFIED'
      ? 'verified'
      : pollResult.status === 'FRAUDULENT'
        ? 'fraudulent'
        : pollResult.status === 'POLLING' || pollResult.status === 'PENDING'
          ? 'checking'
          : null;

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Report Waste</h1>
      <p className="text-gray-500 mb-6">Snap a photo and we&apos;ll handle the rest</p>

      {submitError && (
        <div className="bg-red-50 border border-red-200 text-red-600 px-4 py-3 rounded-xl mb-4">
          {submitError}
          <button onClick={resetForm} className="ml-2 underline">Try again</button>
        </div>
      )}

      {/* --- IDLE / DONE states --- */}
      {(stage === 'idle' || stage === 'done') && !statusFromPoll && (
        <div className="space-y-4">
          {imagePreview ? (
            <div className="relative rounded-2xl overflow-hidden">
              <img src={imagePreview} alt="Captured waste" className="w-full h-64 object-cover" />
              <button
                onClick={resetForm}
                className="absolute top-2 right-2 bg-gray-900/60 text-white p-2 rounded-full"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          ) : (
            <button
              onClick={handleCapture}
              className="w-full h-64 border-2 border-dashed border-green-400 rounded-2xl flex flex-col items-center justify-center space-y-3 hover:bg-green-50 transition-colors"
            >
              <svg className="w-16 h-16 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 13a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
              <span className="text-lg font-medium text-gray-600">Tap to Capture Photo</span>
              <span className="text-sm text-gray-400">We&apos;ll attach your GPS location</span>
            </button>
          )}

          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            onChange={handleFileSelected}
          />

          {geoError && (
            <div className="bg-yellow-50 border border-yellow-200 text-yellow-700 px-4 py-2 rounded-xl text-sm">
              GPS unavailable — location will be estimated.
            </div>
          )}

          {imagePreview && (
            <button
              onClick={handleCapture}
              disabled={geoLoading}
              className="w-full eco-btn bg-green-500 text-white py-4 text-lg font-semibold hover:bg-green-600 disabled:opacity-50 rounded-xl"
            >
              {geoLoading ? 'Getting GPS…' : 'Submit Report'}
            </button>
          )}

          {user && (
            <p className="text-center text-sm text-gray-400">
              Logged in as {user.name}
            </p>
          )}
        </div>
      )}

      {/* --- UPLOADING --- */}
      {stage === 'uploading' && (
        <div className="text-center py-16 space-y-4">
          <div className="animate-spin rounded-full h-16 w-16 border-t-2 border-b-2 border-green-500 mx-auto" />
          <p className="text-lg font-medium text-gray-700">Uploading report…</p>
          <p className="text-sm text-gray-500">Capturing location &amp; submitting image</p>
        </div>
      )}

      {/* --- VERIFYING (202 poll state machine) --- */}
      {stage === 'verifying' && (
        <div className="text-center py-12 space-y-6">
          {statusFromPoll === 'checking' && (
            <>
              <div className="animate-pulse flex justify-center">
                <svg className="w-20 h-20 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
              <div>
                <p className="text-xl font-semibold text-gray-800 mb-1">AI is analyzing your image</p>
                <p className="text-sm text-gray-500">Checking for fraud markers…</p>
              </div>
            </>
          )}

          {statusFromPoll === 'verified' && (
            <>
              <div className="flex justify-center">
                <div className="w-20 h-20 bg-green-100 rounded-full flex items-center justify-center">
                  <svg className="w-12 h-12 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                </div>
              </div>
              <div>
                <p className="text-2xl font-bold text-green-600 mb-1">Report Verified</p>
                <p className="text-sm text-gray-500">Thank you for keeping our community clean!</p>
              </div>
              <button
                onClick={resetForm}
                className="eco-btn bg-green-500 text-white px-8 py-3 hover:bg-green-600 rounded-xl"
              >
                Report Another
              </button>
            </>
          )}

          {statusFromPoll === 'fraudulent' && (
            <>
              <div className="flex justify-center">
                <div className="w-20 h-20 bg-orange-100 rounded-full flex items-center justify-center">
                  <svg className="w-12 h-12 text-orange-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
                  </svg>
                </div>
              </div>
              <div>
                <p className="text-xl font-semibold text-orange-600 mb-1">Flagged for Review</p>
                <p className="text-sm text-gray-500">Our team will manually verify this report.</p>
              </div>
              <button
                onClick={resetForm}
                className="eco-btn bg-orange-500 text-white px-8 py-3 hover:bg-orange-600 rounded-xl"
              >
                Try Again
              </button>
            </>
          )}
        </div>
      )}

      {/* --- ERROR --- */}
      {stage === 'error' && !submitError && (
        <div className="text-center py-12 space-y-4">
          <p className="text-red-600 font-medium">Something went wrong</p>
          <button onClick={resetForm} className="eco-btn bg-green-500 text-white px-8 py-3 rounded-xl">
            Retry
          </button>
        </div>
      )}
    </div>
  );
}
