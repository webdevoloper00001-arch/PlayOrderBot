import React, { useState } from 'react';
import { Sliders, Save, ShieldAlert, DollarSign, KeyRound, Lock, Eye, EyeOff, CheckCircle2, XCircle } from 'lucide-react';
import { Card, CardHeader, CardBody } from '../components/common/Card';
import { Input } from '../components/common/Input';
import { Button } from '../components/common/Button';
import { AlertBanner } from '../components/common/AlertBanner';
import { passwordApi } from '../api/client';

export function SettingsPage() {
  const [minWithdrawal, setMinWithdrawal] = useState('100');
  const [maxWithdrawal, setMaxWithdrawal] = useState('25000');
  const [maintenanceMode, setMaintenanceMode] = useState(false);

  // Password change state
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showCurrent, setShowCurrent] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [isChangingPassword, setIsChangingPassword] = useState(false);
  const [passwordSuccess, setPasswordSuccess] = useState(null);
  const [passwordError, setPasswordError] = useState(null);

  // Strength validation
  const hasMinLength = newPassword.length >= 12;
  const isDifferent = newPassword.length > 0 && newPassword !== currentPassword;
  const classCount = [
    /[a-z]/.test(newPassword),
    /[A-Z]/.test(newPassword),
    /[0-9]/.test(newPassword),
    /[^a-zA-Z0-9]/.test(newPassword),
  ].filter(Boolean).length;
  const hasComplexity = classCount >= 3;
  const passwordsMatch = newPassword.length > 0 && newPassword === confirmPassword;
  const isFormValid = currentPassword.trim() && hasMinLength && isDifferent && hasComplexity && passwordsMatch;

  const handleChangePassword = async (e) => {
    e.preventDefault();
    if (!isFormValid) return;

    setIsChangingPassword(true);
    setPasswordSuccess(null);
    setPasswordError(null);

    try {
      const res = await passwordApi.change(currentPassword, newPassword, confirmPassword);
      if (res.ok) {
        setPasswordSuccess(res.message || 'Admin password updated successfully. Other active sessions revoked.');
        setCurrentPassword('');
        setNewPassword('');
        setConfirmPassword('');
      } else {
        setPasswordError(res.message || 'Failed to update admin password.');
      }
    } catch (err) {
      setPasswordError(err?.message || 'Network error updating password.');
    } finally {
      setIsChangingPassword(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">System & Bot Settings</h2>
          <p className="text-xs text-slate-500 mt-1">Configure operational rules, withdrawal bounds, security credentials, and maintenance modes.</p>
        </div>
        <Button size="sm" icon={Save}>Save Settings</Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card>
          <CardHeader title="Withdrawal Limits" subtitle="Minimum and maximum threshold per transaction in BDT" />
          <CardBody className="space-y-4">
            <Input
              label="Minimum Withdrawal (BDT)"
              type="number"
              value={minWithdrawal}
              onChange={(e) => setMinWithdrawal(e.target.value)}
            />
            <Input
              label="Maximum Single Withdrawal (BDT)"
              type="number"
              value={maxWithdrawal}
              onChange={(e) => setMaxWithdrawal(e.target.value)}
            />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="System Availability" subtitle="Control bot accessibility" />
          <CardBody className="space-y-4">
            <div className="flex items-center justify-between p-3 rounded-lg border border-slate-200">
              <div>
                <h4 className="text-sm font-semibold text-slate-900">Maintenance Mode</h4>
                <p className="text-xs text-slate-500">Temporarily suspend order processing for updates.</p>
              </div>
              <input
                type="checkbox"
                checked={maintenanceMode}
                onChange={(e) => setMaintenanceMode(e.target.checked)}
                className="w-4 h-4 text-brand-600 rounded focus:ring-brand-500"
              />
            </div>
          </CardBody>
        </Card>

        {/* Change Admin Password Card */}
        <Card className="md:col-span-2">
          <CardHeader
            title="Administrator Password Security"
            subtitle="Manage your second-layer authentication password. Changing password revokes all other active sessions."
          />
          <CardBody className="space-y-4">
            {passwordSuccess && (
              <AlertBanner
                variant="success"
                title="Password Updated"
                message={passwordSuccess}
                onClose={() => setPasswordSuccess(null)}
              />
            )}
            {passwordError && (
              <AlertBanner
                variant="error"
                title="Security Update Failed"
                message={passwordError}
                onClose={() => setPasswordError(null)}
              />
            )}

            <form onSubmit={handleChangePassword} className="space-y-4 max-w-xl">
              <div className="space-y-1">
                <label className="block text-xs font-medium text-slate-700">Current Password</label>
                <div className="relative">
                  <input
                    type={showCurrent ? 'text' : 'password'}
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    placeholder="Enter current admin password"
                    disabled={isChangingPassword}
                    className="w-full text-sm rounded-lg border border-slate-300 px-3 py-2 pr-10 focus:outline-none focus:ring-2 focus:ring-brand-200 focus:border-brand-500 disabled:bg-slate-50"
                  />
                  <button
                    type="button"
                    onClick={() => setShowCurrent(!showCurrent)}
                    className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600"
                  >
                    {showCurrent ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-slate-700">New Password</label>
                  <div className="relative">
                    <input
                      type={showNew ? 'text' : 'password'}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="Min 12 characters"
                      disabled={isChangingPassword}
                      className="w-full text-sm rounded-lg border border-slate-300 px-3 py-2 pr-10 focus:outline-none focus:ring-2 focus:ring-brand-200 focus:border-brand-500 disabled:bg-slate-50"
                    />
                    <button
                      type="button"
                      onClick={() => setShowNew(!showNew)}
                      className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600"
                    >
                      {showNew ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>

                <div className="space-y-1">
                  <label className="block text-xs font-medium text-slate-700">Confirm New Password</label>
                  <input
                    type={showNew ? 'text' : 'password'}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-type new password"
                    disabled={isChangingPassword}
                    className="w-full text-sm rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-200 focus:border-brand-500 disabled:bg-slate-50"
                  />
                </div>
              </div>

              {/* Requirement Checklist */}
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/80 space-y-1 text-[11px]">
                <p className="font-semibold text-slate-700 mb-0.5">Password Policy:</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                  <div className="flex items-center gap-1.5">
                    {hasMinLength ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                    ) : (
                      <XCircle className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    )}
                    <span className={hasMinLength ? 'text-emerald-800 font-medium' : 'text-slate-500'}>
                      At least 12 characters ({newPassword.length}/12)
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {hasComplexity ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                    ) : (
                      <XCircle className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    )}
                    <span className={hasComplexity ? 'text-emerald-800 font-medium' : 'text-slate-500'}>
                      At least 3 character classes ({classCount}/3)
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {isDifferent ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                    ) : (
                      <XCircle className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    )}
                    <span className={isDifferent ? 'text-emerald-800 font-medium' : 'text-slate-500'}>
                      Different from current password
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {passwordsMatch ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                    ) : (
                      <XCircle className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    )}
                    <span className={passwordsMatch ? 'text-emerald-800 font-medium' : 'text-slate-500'}>
                      Passwords match
                    </span>
                  </div>
                </div>
              </div>

              <Button
                type="submit"
                size="sm"
                isLoading={isChangingPassword}
                disabled={!isFormValid}
                icon={KeyRound}
              >
                Update Admin Password
              </Button>
            </form>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
