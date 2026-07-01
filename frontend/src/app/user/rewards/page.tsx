'use client';

import { useState, useEffect, useCallback } from 'react';
import { api } from '@/lib/api/client';

interface RewardData {
  totalPoints: number;
  currentTier: { name: string; cashbackPercent: number } | null;
  nextTier: { name: string; pointsNeeded: number } | null;
  referralCode: string;
  referralEarnings: number;
}

interface RedemptionOption {
  id: string;
  label: string;
  icon: string;
  points: number;
  description: string;
  inputLabel: string;
  inputPlaceholder: string;
  inputType: string;
}

const REDEEM_OPTIONS: RedemptionOption[] = [
  { id: 'AIRTIME', label: 'Airtime', icon: 'phone', points: 500, description: 'Convert points to airtime', inputLabel: 'Phone Number', inputPlaceholder: '08012345678', inputType: 'tel' },
  { id: 'DATA', label: 'Mobile Data', icon: 'wifi', points: 1000, description: 'Buy data bundles', inputLabel: 'Phone Number', inputPlaceholder: '08012345678', inputType: 'tel' },
  { id: 'ELECTRICITY', label: 'Electricity Token', icon: 'bolt', points: 2000, description: 'Pay electricity bills', inputLabel: 'Meter Number', inputPlaceholder: '12345678901', inputType: 'text' },
  { id: 'WALLET_CREDIT', label: 'Wallet Credit', icon: 'wallet', points: 1000, description: '1 point = ₦1', inputLabel: '', inputPlaceholder: '', inputType: '' },
  { id: 'DISCOUNT_CODE', label: 'Discount Code', icon: 'tag', points: 300, description: 'Discount on next pickup', inputLabel: '', inputPlaceholder: '', inputType: '' },
];

export default function UserRewards() {
  const [rewards, setRewards] = useState<RewardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedOption, setSelectedOption] = useState<RedemptionOption | null>(null);
  const [targetId, setTargetId] = useState('');
  const [redeeming, setRedeeming] = useState(false);
  const [redemptionResult, setRedemptionResult] = useState<string | null>(null);

  useEffect(() => {
    fetchRewards();
  }, []);

  const fetchRewards = async () => {
    try {
      const data = await api.get<RewardData>('/api/v1/rewards');
      setRewards(data);
    } catch (err) {
      console.error('Failed to fetch rewards', err);
    } finally {
      setLoading(false);
    }
  };

  const copyReferralCode = () => {
    if (rewards?.referralCode) {
      navigator.clipboard.writeText(rewards.referralCode);
    }
  };

  const openRedeem = useCallback((opt: RedemptionOption) => {
    setSelectedOption(opt);
    setTargetId('');
    setRedemptionResult(null);
    setModalOpen(true);
  }, []);

  const handleRedeem = async () => {
    if (!selectedOption) return;
    setRedeeming(true);
    setRedemptionResult(null);

    try {
      const result = await api.post<{ transactionId: string; newBalance: number }>(
        '/api/v1/rewards/redeem',
        {
          reward_type: selectedOption.id,
          points: selectedOption.points,
          target_identifier: targetId || undefined,
        },
      );

      setRedemptionResult(`Redeemed successfully! New balance: ${result.newBalance} points`);
      setRewards((prev) =>
        prev ? { ...prev, totalPoints: result.newBalance } : prev,
      );
    } catch (err: any) {
      setRedemptionResult(err.detail || 'Redemption failed');
    } finally {
      setRedeeming(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-12">
        <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-green-500"></div>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Rewards &amp; Referrals</h1>

      {/* Live points balance */}
      <div className="bg-gradient-to-r from-green-500 to-emerald-600 rounded-2xl p-6 text-white mb-6">
        <p className="text-green-100 mb-1">Green Points Balance</p>
        <p className="text-5xl font-bold mb-2 transition-all duration-500">
          {rewards?.totalPoints?.toLocaleString() || 0}
        </p>
        {rewards?.currentTier && (
          <p className="text-green-100">
            {rewards.currentTier.name} Tier &mdash; {rewards.currentTier.cashbackPercent * 100}% cashback
          </p>
        )}
      </div>

      {/* Referral + earnings */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-2xl shadow-sm p-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">Referral Program</h3>
          <div className="bg-green-50 rounded-xl p-4 mb-4">
            <p className="text-sm text-gray-600 mb-2">Your Referral Code</p>
            <div className="flex items-center justify-between">
              <span className="text-2xl font-bold text-green-600">{rewards?.referralCode || 'N/A'}</span>
              <button
                onClick={copyReferralCode}
                className="px-4 py-2 bg-green-500 text-white rounded-lg text-sm hover:bg-green-600"
              >
                Copy
              </button>
            </div>
          </div>
          <p className="text-sm text-gray-500">Earn 500 points when someone signs up with your code!</p>
        </div>

        <div className="bg-white rounded-2xl shadow-sm p-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">Referral Earnings</h3>
          <p className="text-3xl font-bold text-green-600 mb-2">{rewards?.referralEarnings || 0}</p>
          <p className="text-sm text-gray-500">points earned from referrals</p>
        </div>
      </div>

      {/* Tier progress */}
      {rewards?.nextTier && (
        <div className="bg-white rounded-2xl shadow-sm p-6 mb-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">Next Tier</h3>
          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-gray-900">{rewards.nextTier.name}</p>
              <p className="text-sm text-gray-500">{rewards.nextTier.pointsNeeded} more points needed</p>
            </div>
            <div className="text-right">
              <p className="text-sm text-gray-500">Progress</p>
              <div className="w-32 h-2 bg-gray-200 rounded-full mt-1">
                <div
                  className="h-2 bg-green-500 rounded-full"
                  style={{ width: `${Math.min(100, (rewards.totalPoints / (rewards.totalPoints + rewards.nextTier.pointsNeeded)) * 100)}%` }}
                />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Instant redemption panel */}
      <div className="bg-white rounded-2xl shadow-sm p-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">Instant Redemption</h3>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
          {REDEEM_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              onClick={() => openRedeem(opt)}
              className="p-4 border rounded-xl text-left hover:border-green-500 hover:bg-green-50 transition-all"
            >
              <p className="font-semibold text-gray-900">{opt.label}</p>
              <p className="text-sm text-gray-500">{opt.description}</p>
              <p className="text-xs text-green-600 mt-1">{opt.points.toLocaleString()} pts</p>
            </button>
          ))}
        </div>
      </div>

      {/* Redemption modal */}
      {modalOpen && selectedOption && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/50">
          <div className="bg-white rounded-2xl shadow-xl p-6 w-full max-w-sm mx-4">
            <h3 className="text-xl font-bold text-gray-900 mb-2">{selectedOption.label}</h3>
            <p className="text-sm text-gray-500 mb-4">{selectedOption.points.toLocaleString()} points required</p>

            {redemptionResult ? (
              <div className="space-y-4">
                <p className={redemptionResult.includes('failed') ? 'text-red-600' : 'text-green-600'}>
                  {redemptionResult}
                </p>
                <button
                  onClick={() => setModalOpen(false)}
                  className="w-full eco-btn bg-gray-100 text-gray-700 hover:bg-gray-200 rounded-xl"
                >
                  Close
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                {selectedOption.inputLabel && (
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">{selectedOption.inputLabel}</label>
                    <input
                      type={selectedOption.inputType}
                      className="eco-input"
                      placeholder={selectedOption.inputPlaceholder}
                      value={targetId}
                      onChange={(e) => setTargetId(e.target.value)}
                    />
                  </div>
                )}
                <button
                  onClick={handleRedeem}
                  disabled={redeeming || (selectedOption.inputLabel !== '' && !targetId)}
                  className="w-full eco-btn bg-green-500 text-white hover:bg-green-600 disabled:opacity-50 rounded-xl"
                >
                  {redeeming ? 'Processing…' : `Redeem ${selectedOption.points.toLocaleString()} Points`}
                </button>
                <button
                  onClick={() => setModalOpen(false)}
                  className="w-full text-sm text-gray-500 hover:text-gray-700"
                >
                  Cancel
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
