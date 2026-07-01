'use client';

import { useState, useEffect, useCallback } from 'react';
import dynamic from 'next/dynamic';
import { api } from '@/lib/api/client';

const ClusterMap = dynamic(() => import('@/components/map/ClusterMap'), {
  ssr: false,
  loading: () => (
    <div className="w-full h-[600px] bg-gray-100 rounded-xl flex items-center justify-center">
      <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-green-500" />
    </div>
  ),
});

interface Cluster {
  cluster_geometry: Record<string, unknown>;
  report_count: number;
  waste_types: string[];
}

export default function AdminHotspots() {
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [loading, setLoading] = useState(true);
  const [eps, setEps] = useState(0.001);
  const [minPoints, setMinPoints] = useState(2);

  const fetchHotspots = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<Cluster[]>(
        `/api/v1/reports/hotspots?eps=${eps}&min_points=${minPoints}`,
      );
      setClusters(data);
    } catch (err) {
      console.error('Failed to fetch hotspots', err);
    } finally {
      setLoading(false);
    }
  }, [eps, minPoints]);

  useEffect(() => {
    fetchHotspots();
  }, [fetchHotspots]);

  const totalReports = clusters.reduce((s, c) => s + c.report_count, 0);
  const densityColor =
    totalReports >= 200
      ? 'text-red-600'
      : totalReports >= 100
        ? 'text-orange-600'
        : 'text-green-600';

  return (
    <div>
      <h2 className="text-lg font-semibold text-gray-800 mb-6">
        Waste Hotspot Map
      </h2>

      {/* Stats row */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow-sm p-4">
          <p className="text-sm text-gray-500">Clusters</p>
          <p className="text-2xl font-bold text-gray-900">{clusters.length}</p>
        </div>
        <div className="bg-white rounded-xl shadow-sm p-4">
          <p className="text-sm text-gray-500">Total Reports</p>
          <p className={`text-2xl font-bold ${densityColor}`}>{totalReports}</p>
        </div>
        <div className="bg-white rounded-xl shadow-sm p-4">
          <p className="text-sm text-gray-500">Cluster Radius</p>
          <p className="text-2xl font-bold text-gray-900">
            {(eps * 111_000).toFixed(0)}m
          </p>
        </div>
        <div className="bg-white rounded-xl shadow-sm p-4">
          <p className="text-sm text-gray-500">Min Points/Cluster</p>
          <p className="text-2xl font-bold text-gray-900">{minPoints}</p>
        </div>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl shadow-sm p-4 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Cluster Radius: {(eps * 111_000).toFixed(0)}m
            </label>
            <input
              type="range"
              min={0.0001}
              max={0.01}
              step={0.0001}
              value={eps}
              onChange={(e) => setEps(parseFloat(e.target.value))}
              className="w-full accent-green-500"
            />
            <div className="flex justify-between text-xs text-gray-400 mt-1">
              <span>11m</span>
              <span>1.1km</span>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Minimum Points: {minPoints}
            </label>
            <input
              type="range"
              min={1}
              max={20}
              step={1}
              value={minPoints}
              onChange={(e) => setMinPoints(parseInt(e.target.value))}
              className="w-full accent-green-500"
            />
            <div className="flex justify-between text-xs text-gray-400 mt-1">
              <span>1</span>
              <span>20</span>
            </div>
          </div>
        </div>

        <button
          onClick={fetchHotspots}
          disabled={loading}
          className="mt-4 px-6 py-2 bg-green-500 text-white rounded-xl hover:bg-green-600 disabled:opacity-50 text-sm"
        >
          {loading ? 'Refreshing…' : 'Refresh Map'}
        </button>
      </div>

      {/* Map */}
      <div className="bg-white rounded-xl shadow-sm overflow-hidden">
        <div className="h-[600px]">
          <ClusterMap clusters={clusters} />
        </div>
      </div>

      {/* Cluster legend */}
      <div className="mt-4 flex flex-wrap gap-4 text-xs text-gray-600">
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded-full bg-[#16a34a]" /> &lt;5 reports
        </span>
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded-full bg-[#65a30d]" /> 5&ndash;9
        </span>
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded-full bg-[#d97706]" /> 10&ndash;19
        </span>
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded-full bg-[#ea580c]" /> 20&ndash;49
        </span>
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded-full bg-[#dc2626]" /> 50+
        </span>
      </div>
    </div>
  );
}
