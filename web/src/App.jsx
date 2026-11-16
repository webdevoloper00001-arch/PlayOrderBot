import React, { useState, useEffect } from 'react';
import { useTelegramAuth } from './hooks/useTelegramAuth';
import { AppLayout } from './components/layout/AppLayout';
import { LoadingSpinner } from './components/common/LoadingSpinner';
import { AlertBanner } from './components/common/AlertBanner';
import { Button } from './components/common/Button';
import { PasswordGate } from './components/auth/PasswordGate';
import { Shield, Lock, Terminal, RefreshCw } from 'lucide-react';

// Modular Page Views
import { DashboardPage } from './pages/DashboardPage';
import { OrdersPage } from './pages/OrdersPage';
import { UsersPage } from './pages/UsersPage';
import { WithdrawalsPage } from './pages/WithdrawalsPage';
import { PaymentMethodsPage } from './pages/PaymentMethodsPage';
import { LedgerPage } from './pages/LedgerPage';
import { RefundsPage } from './pages/RefundsPage';
import { BroadcastPage } from './pages/BroadcastPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';
import { RolesPage } from './pages/RolesPage';
import { AuditTrailPage } from './pages/AuditTrailPage';

export function App() {
  const {
    isAuthenticated,
    adminUser,
    isLoading,
    authError,
    isTelegramEnv,
    authenticate,
    logout,
  } = useTelegramAuth();

  const [activeModule, setActiveModule] = useState('dashboard');
  const [devInitData, setDevInitData] = useState('');
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isPasswordVerified, setIsPasswordVerified] = useState(false);

  // Listen for backend 403 password_verification_required signals
  useEffect(() => {
    const handlePasswordRequired = () => {
      setIsPasswordVerified(false);
    };
    window.addEventListener('admin:password_required', handlePasswordRequired);
    return () => {
      window.removeEventListener('admin:password_required', handlePasswordRequired);
    };
  }, []);

  const handleLogout = async () => {
    setIsPasswordVerified(false);
    await logout();
  };

  const handleRefresh = async () => {
    setIsRefreshing(true);
    try {
      await new Promise((res) => setTimeout(res, 500));
    } finally {
      setIsRefreshing(false);
    }
  };

  // 1. Loading state during initial authentication handshake
  if (isLoading) {
    return <LoadingSpinner fullScreen message="Authenticating Telegram Admin Session..." />;
  }

  // 2. Unauthenticated state: Login & Handshake interface
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-white rounded-2xl shadow-elevated border border-slate-200/80 p-6 sm:p-8 space-y-6">
          <div className="text-center space-y-2">
            <div className="mx-auto w-12 h-12 rounded-2xl bg-brand-600 text-white flex items-center justify-center shadow-md shadow-brand-500/20">
              <Shield className="w-6 h-6" />
            </div>
            <h1 className="text-xl font-bold text-slate-900 tracking-tight">Admin Control Center</h1>
            <p className="text-xs text-slate-500">
              Secure authentication via Telegram Mini App cryptographic handshake
            </p>
          </div>

          {authError && (
            <AlertBanner
              variant="error"
              title="Access Restricted"
              message={authError}
            />
          )}

          {isTelegramEnv ? (
            <div className="space-y-4">
              <p className="text-xs text-slate-600 text-center">
                Press the button below to retry the cryptographic initData handshake with the backend.
              </p>
              <Button
                fullWidth
                size="md"
                onClick={() => authenticate()}
                icon={RefreshCw}
              >
                Retry Handshake
              </Button>
            </div>
          ) : (
            <div className="space-y-4 pt-2 border-t border-slate-100">
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
                <Terminal className="w-4 h-4 text-brand-600" />
                <span>Development & Diagnostic Mode</span>
              </div>
              <p className="text-[11px] text-slate-500">
                Not running inside Telegram client. To test authentication, paste sample initData or launch directly via Telegram bot.
              </p>
              <input
                type="text"
                placeholder="query_id=...&user=...&hash=..."
                value={devInitData}
                onChange={(e) => setDevInitData(e.target.value)}
                className="w-full text-xs font-mono p-2.5 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-brand-200"
              />
              <Button
                fullWidth
                size="sm"
                variant="primary"
                onClick={() => authenticate(devInitData)}
                disabled={!devInitData.trim()}
              >
                Verify Sample initData
              </Button>
            </div>
          )}
        </div>
      </div>
    );
  }

  // 3. Second-layer password gate: Authenticated Telegram admin must verify password
  if (!isPasswordVerified) {
    return (
      <PasswordGate
        adminUser={adminUser}
        onUnlocked={() => setIsPasswordVerified(true)}
        onLogout={handleLogout}
      />
    );
  }

  // 4. Authenticated shell with modular routing
  const renderActiveModule = () => {
    switch (activeModule) {
      case 'dashboard':
        return <DashboardPage onNavigate={setActiveModule} />;
      case 'orders':
        return <OrdersPage />;
      case 'users':
        return <UsersPage />;
      case 'withdrawals':
        return <WithdrawalsPage />;
      case 'payment-methods':
        return <PaymentMethodsPage />;
      case 'ledger':
        return <LedgerPage />;
      case 'refunds':
        return <RefundsPage />;
      case 'broadcast':
        return <BroadcastPage />;
      case 'reports':
        return <ReportsPage />;
      case 'settings':
        return <SettingsPage />;
      case 'roles':
        return <RolesPage />;
      case 'audit-trail':
        return <AuditTrailPage />;
      default:
        return <DashboardPage onNavigate={setActiveModule} />;
    }
  };

  return (
    <AppLayout
      activeModule={activeModule}
      onSelectModule={setActiveModule}
      adminUser={adminUser}
      onLogout={handleLogout}
      isTelegramEnv={isTelegramEnv}
      onRefresh={handleRefresh}
      isRefreshing={isRefreshing}
    >
      {renderActiveModule()}
    </AppLayout>
  );
}

export default App;
