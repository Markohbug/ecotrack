'use client';

import { useState, useEffect } from 'react';
import { api, ApiError } from '@/lib/api/client';

export default function CollectorDashboard() {
  const [stats, setStats] = useState({ activePickups: 0, completedToday: 0, earnings: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const data = await api.get<{ active_pickups: number; completed_today: number; earnings: number }>('/api/v1/collector/stats');
        setStats({
          activePickups: data.active_pickups ?? 0,
          completedToday: data.completed_today ?? 0,
          earnings: data.earnings ?? 0,
        });
      } catch (err) {
        const msg = err instanceof ApiError ? err.detail : 'Failed to load stats';
        setError(msg);
      } finally {
        setLoading(false);
      }
    };
    fetchStats();
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-green-500"></div>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Collector Dashboard</h1>

      {error && (
        <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-xl text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div className="bg-white rounded-2xl shadow-sm p-6">
          <p className="text-sm text-gray-500 mb-2">Active Pickups</p>
          <p className="text-3xl font-bold text-blue-600">{stats.activePickups}</p>
        </div>
        <div className="bg-white rounded-2xl shadow-sm p-6">
          <p className="text-sm text-gray-500 mb-2">Completed Today</p>
          <p className="text-3xl font-bold text-green-600">{stats.completedToday}</p>
        </div>
        <div className="bg-white rounded-2xl shadow-sm p-6">
          <p className="text-sm text-gray-500 mb-2">Total Earnings</p>
          <p className="text-3xl font-bold text-purple-600">₦{stats.earnings.toLocaleString()}</p>
        </div>
      </div>

      <div className="bg-white rounded-2xl shadow-sm p-6">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">Available Pickups</h2>
        <p className="text-gray-500">No available pickups at the moment.</p>
      </div>
    </div>
  );
}
