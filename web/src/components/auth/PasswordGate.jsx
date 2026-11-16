import React, { useState, useEffect, useCallback } from 'react';
import { passwordApi } from '../../api/client';
import { Button } from '../common/Button';
import { AlertBanner } from '../common/AlertBanner';
import {
  Lock,
  Shield,
  KeyRound,
  Eye,
  EyeOff,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  LogOut,
  RefreshCw,
} from 'lucide-react';

export function PasswordGate({ onUnlocked, onLogout, adminUser }) {
  const [statusLoading, setStatusLoading] = useState(true);
  const [isConfigured, setIsConfigured] = useState(false);
  const [isVerified, setIsVerified] = useState(false);
  const [lockoutRemaining, setLockoutRemaining] = useState(0);

  // Form states
  const [unlockPassword, setUnlockPassword] = useState('');
  const [setupPassword, setSetupPassword] = useState('');
  const [setupConfirm, setSetupConfirm] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);
  const [successMessage, setSuccessMessage] = useState(null);

  // Check password status
  const checkStatus = useCallback(async () => {
    setStatusLoading(true);
    setErrorMessage(null);
    try {
      const res = await passwordApi.getStatus();
      if (res.ok) {
        setIsConfigured(Boolean(res.configured));
        setIsVerified(Boolean(res.verified));
        if (res.locked && res.retry_after > 0) {
          setLockoutRemaining(res.retry_after);
        } else {
          setLockoutRemaining(0);
        }
        if (res.verified) {
          onUnlocked();
        }
      } else {
        setErrorMessage(res.message || 'Failed to check admin password status.');
      }
    } catch (err) {
      setErrorMessage(err?.message || 'Network error checking password status.');
    } finally {
      setStatusLoading(false);
    }
  }, [onUnlocked]);

  useEffect(() => {
    checkStatus();
  }, [checkStatus]);

  // Lockout countdown timer
  useEffect(() => {
    if (lockoutRemaining <= 0) return;
    const interval = setInterval(() => {
      setLockoutRemaining((prev) => {
        if (prev <= 1) {
          clearInterval(interval);
          checkStatus();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(interval);
  }, [lockoutRemaining, checkStatus]);

  // Setup strength rules
  const hasMinLength = setupPassword.length >= 12;
  const hasDiversity = new Set(setupPassword).size >= 4;
  const classCount = [
    /[a-z]/.test(setupPassword),
    /[A-Z]/.test(setupPassword),
    /[0-9]/.test(setupPassword),
    /[^a-zA-Z0-9]/.test(setupPassword),
  ].filter(Boolean).length;
  const hasComplexity = classCount >= 3;
  const passwordsMatch = setupPassword.length > 0 && setupPassword === setupConfirm;
  const isSetupValid = hasMinLength && hasDiversity && hasComplexity && passwordsMatch;

  // Handle first-time password setup
  const handleSetup = async (e) => {
    e.preventDefault();
    if (!isSetupValid) return;

    setIsSubmitting(true);
    setErrorMessage(null);
    try {
      const res = await passwordApi.setup(setupPassword, setupConfirm);
      if (res.ok && res.verified) {
        setIsVerified(true);
        setIsConfigured(true);
        setSuccessMessage('Admin password configured successfully!');
        setTimeout(() => {
          onUnlocked();
        }, 400);
      } else {
        setErrorMessage(res.message || 'Password setup failed.');
      }
    } catch (err) {
      setErrorMessage(err?.message || 'Network error during password setup.');
    } finally {
      setIsSubmitting(false);
    }
  };

  // Handle password unlock
  const handleUnlock = async (e) => {
    e.preventDefault();
    if (!unlockPassword || lockoutRemaining > 0) return;

    setIsSubmitting(true);
    setErrorMessage(null);
    try {
      const res = await passwordApi.verify(unlockPassword);
      if (res.ok && res.verified) {
        setIsVerified(true);
        setUnlockPassword('');
        onUnlocked();
      } else {
        if (res.status === 429 || res.error === 'rate_limited') {
          const waitTime = res.retry_after || 60;
          setLockoutRemaining(waitTime);
          setErrorMessage(`Too many failed attempts. Temporary lockout for ${waitTime} seconds.`);
        } else {
          setErrorMessage(res.message || 'Incorrect admin password.');
        }
      }
    } catch (err) {
      setErrorMessage(err?.message || 'Network error during password verification.');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (statusLoading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <div className="text-center space-y-3">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-brand-600"></div>
          <p className="text-xs text-slate-500 font-medium">Checking security layer status...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-elevated border border-slate-200/80 p-6 sm:p-8 space-y-6">
        {/* Header Badge */}
        <div className="text-center space-y-2">
          <div className="mx-auto w-12 h-12 rounded-2xl bg-brand-600 text-white flex items-center justify-center shadow-md shadow-brand-500/20">
            {isConfigured ? <Lock className="w-6 h-6" /> : <KeyRound className="w-6 h-6" />}
          </div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">
            {isConfigured ? 'Admin Verification Required' : 'First-Time Password Setup'}
          </h1>
          <p className="text-xs text-slate-500 max-w-xs mx-auto">
            {isConfigured
              ? 'Enter your second-layer administrator password to access the Control Center.'
              : 'Initialize your secondary password to safeguard sensitive financial transactions.'}
          </p>
        </div>

        {/* Telegram Admin Identity Tag */}
        {adminUser && (
          <div className="flex items-center justify-between px-3 py-2 bg-slate-50 rounded-xl border border-slate-200/60 text-xs text-slate-600">
            <div className="flex items-center gap-2">
              <Shield className="w-4 h-4 text-brand-600 shrink-0" />
              <span className="font-medium text-slate-800">
                {adminUser.first_name || 'Admin'}
                {adminUser.username ? ` (@${adminUser.username})` : ''}
              </span>
            </div>
            <span className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 bg-emerald-100 text-emerald-800 rounded-full">
              Layer 1 OK
            </span>
          </div>
        )}

        {/* Error / Alert Banners */}
        {errorMessage && (
          <AlertBanner
            variant="error"
            title="Authentication Error"
            message={errorMessage}
            onClose={() => setErrorMessage(null)}
          />
        )}
        {successMessage && (
          <AlertBanner
            variant="success"
            title="Setup Complete"
            message={successMessage}
          />
        )}

        {/* Rate Limiting Active Banner */}
        {lockoutRemaining > 0 && (
          <div className="p-3 bg-amber-50 rounded-xl border border-amber-200 flex items-start gap-3 text-amber-900 text-xs">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Temporary Lockout Active</p>
              <p className="text-amber-800 mt-0.5">
                Too many failed attempts. You may retry in{' '}
                <span className="font-bold text-amber-950 font-mono text-sm">{lockoutRemaining}s</span>.
              </p>
            </div>
          </div>
        )}

        {/* FORM 1: Unlock Existing Password */}
        {isConfigured ? (
          <form onSubmit={handleUnlock} className="space-y-4">
            <div className="space-y-1">
              <label className="block text-xs font-medium text-slate-700">Admin Password</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={unlockPassword}
                  onChange={(e) => setUnlockPassword(e.target.value)}
                  placeholder="Enter administrator password"
                  disabled={isSubmitting || lockoutRemaining > 0}
                  autoFocus
                  className="w-full text-sm rounded-lg border border-slate-300 px-3 py-2 pr-10 focus:outline-none focus:ring-2 focus:ring-brand-200 focus:border-brand-500 disabled:bg-slate-50 disabled:text-slate-400"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              fullWidth
              size="md"
              isLoading={isSubmitting}
              disabled={!unlockPassword.trim() || lockoutRemaining > 0}
              icon={Lock}
            >
              {lockoutRemaining > 0 ? `Locked (${lockoutRemaining}s)` : 'Unlock Admin Panel'}
            </Button>
          </form>
        ) : (
          /* FORM 2: First-Time Password Setup */
          <form onSubmit={handleSetup} className="space-y-4">
            <div className="space-y-1">
              <label className="block text-xs font-medium text-slate-700">New Admin Password</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={setupPassword}
                  onChange={(e) => setSetupPassword(e.target.value)}
                  placeholder="At least 12 characters"
                  disabled={isSubmitting}
                  autoFocus
                  className="w-full text-sm rounded-lg border border-slate-300 px-3 py-2 pr-10 focus:outline-none focus:ring-2 focus:ring-brand-200 focus:border-brand-500 disabled:bg-slate-50"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div className="space-y-1">
              <label className="block text-xs font-medium text-slate-700">Confirm Password</label>
              <input
                type={showPassword ? 'text' : 'password'}
                value={setupConfirm}
                onChange={(e) => setSetupConfirm(e.target.value)}
                placeholder="Re-type new password"
                disabled={isSubmitting}
                className="w-full text-sm rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-200 focus:border-brand-500 disabled:bg-slate-50"
              />
            </div>

            {/* Password Policy Checklist */}
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/80 space-y-1.5 text-[11px]">
              <p className="font-semibold text-slate-700 mb-1">Security Requirements:</p>
              <div className="flex items-center gap-1.5">
                {hasMinLength ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                )}
                <span className={hasMinLength ? 'text-emerald-800 font-medium' : 'text-slate-500'}>
                  At least 12 characters long ({setupPassword.length}/12)
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                {hasComplexity ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                )}
                <span className={hasComplexity ? 'text-emerald-800 font-medium' : 'text-slate-500'}>
                  Mix of uppercase, lowercase, numbers, or symbols ({classCount}/3)
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                {hasDiversity ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                )}
                <span className={hasDiversity ? 'text-emerald-800 font-medium' : 'text-slate-500'}>
                  High entropy (not repetitive or sequential)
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

            <Button
              type="submit"
              fullWidth
              size="md"
              isLoading={isSubmitting}
              disabled={!isSetupValid}
              icon={KeyRound}
            >
              Set Admin Password & Unlock
            </Button>
          </form>
        )}

        {/* Footer actions */}
        <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <button
            type="button"
            onClick={checkStatus}
            className="inline-flex items-center gap-1 hover:text-slate-700 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Check Status</span>
          </button>

          {onLogout && (
            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-1 text-rose-600 hover:text-rose-700 transition-colors font-medium"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Exit Admin Session</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export default PasswordGate;
