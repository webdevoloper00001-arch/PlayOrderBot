import React, { useState, useEffect, useCallback } from 'react';
import {
  Search,
  UserCheck,
  Shield,
  Ban,
  RefreshCw,
  Wallet,
  Clock,
  ShoppingCart,
  ArrowDownLeft,
  ChevronLeft,
  ChevronRight,
  UserX,
  FileText,
} from 'lucide-react';
import { Card } from '../components/common/Card';
import { Table, TableHead, TableBody, TableRow, TableCell } from '../components/common/Table';
import { Badge } from '../components/common/Badge';
import { Input } from '../components/common/Input';
import { Button } from '../components/common/Button';
import { Modal } from '../components/common/Modal';
import { LoadingSpinner } from '../components/common/LoadingSpinner';
import { EmptyState } from '../components/common/EmptyState';
import { AlertBanner } from '../components/common/AlertBanner';
import { usersApi } from '../api/client';

const STATUS_TABS = [
  { key: 'ALL', label: 'All Users' },
  { key: 'ACTIVE', label: 'Active' },
  { key: 'SUSPENDED', label: 'Suspended' },
  { key: 'BLOCKED', label: 'Blocked' },
];

export function UsersPage() {
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [searchInput, setSearchInput] = useState('');
  const [searchTerm, setSearchTerm] = useState('');

  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const limit = 20;

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionSuccess, setActionSuccess] = useState(null);

  // User Profile Detail Modal state
  const [selectedUser, setSelectedUser] = useState(null);
  const [activeTab, setActiveTab] = useState('orders'); // 'orders' | 'withdrawals' | 'transactions'
  const [historyLoading, setHistoryLoading] = useState(false);
  const [userOrders, setUserOrders] = useState([]);
  const [userWithdrawals, setUserWithdrawals] = useState([]);
  const [userTransactions, setUserTransactions] = useState([]);

  // Status Change State
  const [statusModalOpen, setStatusModalOpen] = useState(false);
  const [targetStatus, setTargetStatus] = useState('ACTIVE');
  const [statusReason, setStatusReason] = useState('');
  const [statusSubmitting, setStatusSubmitting] = useState(false);
  const [statusError, setStatusError] = useState(null);

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await usersApi.list({
        status: statusFilter,
        search: searchTerm,
        limit,
        offset,
      });

      if (res.ok) {
        setUsers(Array.isArray(res.users) ? res.users : []);
        setTotal(typeof res.total === 'number' ? res.total : 0);
      } else {
        setError(res.message || 'Failed to retrieve users.');
      }
    } catch (err) {
      setError(err?.message || 'Error querying users from database.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, searchTerm, offset]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setOffset(0);
    setSearchTerm(searchInput.trim());
  };

  const handleOpenUser = async (userId) => {
    setSelectedUser(null);
    setActiveTab('orders');
    setUserOrders([]);
    setUserWithdrawals([]);
    setUserTransactions([]);
    try {
      const res = await usersApi.get(userId);
      if (res.ok && res.user) {
        setSelectedUser(res.user);
        loadSubHistory(userId, 'orders');
      } else {
        setError(res.message || 'Failed to load user profile.');
      }
    } catch (err) {
      setError(err?.message || 'Error loading user profile.');
    }
  };

  const loadSubHistory = async (userId, tab) => {
    setActiveTab(tab);
    setHistoryLoading(true);
    try {
      if (tab === 'orders') {
        const res = await usersApi.getOrders(userId, 30);
        if (res.ok) setUserOrders(Array.isArray(res.orders) ? res.orders : []);
      } else if (tab === 'withdrawals') {
        const res = await usersApi.getWithdrawals(userId, 30);
        if (res.ok) setUserWithdrawals(Array.isArray(res.withdrawals) ? res.withdrawals : []);
      } else if (tab === 'transactions') {
        const res = await usersApi.getTransactions(userId, 30);
        if (res.ok) setUserTransactions(Array.isArray(res.transactions) ? res.transactions : []);
      }
    } catch (err) {
      console.error('Failed to load sub-history:', err);
    } finally {
      setHistoryLoading(false);
    }
  };

  const handleStatusChangeSubmit = async () => {
    if (!selectedUser) return;
    setStatusSubmitting(true);
    setStatusError(null);
    try {
      const res = await usersApi.setStatus(selectedUser.user_id, {
        status: targetStatus,
        reason: statusReason.trim(),
      });

      if (res.ok) {
        setActionSuccess(`User ${selectedUser.user_id} status updated to ${targetStatus}.`);
        setStatusModalOpen(false);
        // Refresh detail and table
        setSelectedUser((prev) => ({ ...prev, status: targetStatus }));
        fetchUsers();
      } else {
        setStatusError(res.message || 'Failed to update user status.');
      }
    } catch (err) {
      setStatusError(err?.message || 'Error updating user status.');
    } finally {
      setStatusSubmitting(false);
    }
  };

  const getStatusBadge = (status) => {
    switch (status) {
      case 'ACTIVE':
        return <Badge variant="success" dot>Active</Badge>;
      case 'SUSPENDED':
        return <Badge variant="warning" dot>Suspended</Badge>;
      case 'BLOCKED':
        return <Badge variant="danger" dot>Blocked</Badge>;
      default:
        return <Badge variant="neutral">{status}</Badge>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">User Directory</h2>
          <p className="text-xs text-slate-500 mt-1">
            Server-side search, user balances, and complete double-entry transaction ledgers.
          </p>
        </div>
        <Button size="sm" variant="outline" onClick={fetchUsers} disabled={loading}>
          <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {actionSuccess && (
        <AlertBanner
          variant="success"
          title="Operation Succeeded"
          message={actionSuccess}
          onDismiss={() => setActionSuccess(null)}
        />
      )}

      {error && (
        <AlertBanner
          variant="error"
          title="Users Query Notice"
          message={error}
          onDismiss={() => setError(null)}
        />
      )}

      <Card>
        {/* Filters and Search */}
        <div className="p-4 border-b border-slate-100 flex flex-col sm:flex-row gap-3 items-center justify-between">
          <div className="flex gap-1 bg-slate-100 p-1 rounded-lg w-full sm:w-auto">
            {STATUS_TABS.map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => {
                  setOffset(0);
                  setStatusFilter(tab.key);
                }}
                className={`px-3 py-1.5 text-xs font-semibold rounded-md transition-colors ${
                  statusFilter === tab.key
                    ? 'bg-white text-slate-900 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <form onSubmit={handleSearchSubmit} className="w-full sm:w-72 flex gap-2">
            <Input
              icon={Search}
              placeholder="Search by ID or username..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
            <Button size="sm" type="submit" variant="primary">
              Filter
            </Button>
          </form>
        </div>

        {/* Users Table */}
        {loading ? (
          <div className="py-16 flex justify-center">
            <LoadingSpinner size="lg" text="Loading users from database..." />
          </div>
        ) : (!Array.isArray(users) || users.length === 0) ? (
          <EmptyState
            title="No users found"
            description={searchTerm ? `No users matched "${searchTerm}".` : 'No users in this standing.'}
            actionLabel="Reset Search"
            onAction={() => {
              setStatusFilter('ALL');
              setSearchInput('');
              setSearchTerm('');
              setOffset(0);
            }}
          />
        ) : (
          <>
            <Table>
              <TableHead>
                <tr>
                  <TableCell isHeader>Telegram ID</TableCell>
                  <TableCell isHeader>Name / Handle</TableCell>
                  <TableCell isHeader>Available Balance</TableCell>
                  <TableCell isHeader>Pending Balance</TableCell>
                  <TableCell isHeader>Status</TableCell>
                  <TableCell isHeader>Joined</TableCell>
                  <TableCell isHeader className="text-right">Actions</TableCell>
                </tr>
              </TableHead>
              <TableBody>
                {users.map((u) => {
                  const availBdt = (u.balance_minor || 0) / 100;
                  const pendBdt = (u.pending_minor || 0) / 100;
                  return (
                    <TableRow key={u.user_id}>
                      <TableCell className="font-mono text-xs text-slate-600 font-semibold">
                        {u.user_id}
                      </TableCell>
                      <TableCell>
                        <div className="font-medium text-slate-900">
                          {u.first_name || 'Anonymous User'} {u.last_name || ''}
                        </div>
                        <div className="text-xs text-slate-400">
                          {u.username ? `@${u.username}` : 'No username'}
                        </div>
                      </TableCell>
                      <TableCell className="font-bold text-slate-900">
                        ৳{availBdt.toFixed(2)} BDT
                      </TableCell>
                      <TableCell className="text-xs text-slate-500">
                        {pendBdt > 0 ? `৳${pendBdt.toFixed(2)} BDT` : '৳0.00'}
                      </TableCell>
                      <TableCell>{getStatusBadge(u.status || 'ACTIVE')}</TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {u.created_at ? u.created_at.split('T')[0] : 'N/A'}
                      </TableCell>
                      <TableCell className="text-right">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleOpenUser(u.user_id)}
                        >
                          Profile
                        </Button>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>

            {/* Pagination Controls */}
            <div className="p-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
              <div>
                Showing <span className="font-semibold text-slate-800">{offset + 1}</span> to{' '}
                <span className="font-semibold text-slate-800">{Math.min(offset + limit, total)}</span> of{' '}
                <span className="font-semibold text-slate-800">{total}</span> users
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={offset === 0}
                  onClick={() => setOffset((prev) => Math.max(0, prev - limit))}
                >
                  <ChevronLeft className="w-3.5 h-3.5 mr-1" />
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={offset + limit >= total}
                  onClick={() => setOffset((prev) => prev + limit)}
                >
                  Next
                  <ChevronRight className="w-3.5 h-3.5 ml-1" />
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>

      {/* User Profile Modal */}
      {selectedUser && (
        <Modal
          isOpen={true}
          onClose={() => setSelectedUser(null)}
          title={`User Profile: ${selectedUser.first_name || 'User'} (${selectedUser.user_id})`}
          maxWidth="max-w-2xl"
        >
          <div className="space-y-4">
            {/* User Overview Header */}
            <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div>
                <span className="text-slate-400 block">Telegram ID</span>
                <span className="font-mono font-semibold text-slate-900">{selectedUser.user_id}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Handle</span>
                <span className="font-medium text-brand-600">
                  {selectedUser.username ? `@${selectedUser.username}` : 'None'}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Available Vault</span>
                <span className="font-bold text-slate-900">
                  ৳{((selectedUser.balance_minor || 0) / 100).toFixed(2)} BDT
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Status Standing</span>
                <div className="flex items-center gap-2 mt-0.5">
                  {getStatusBadge(selectedUser.status || 'ACTIVE')}
                  <button
                    type="button"
                    onClick={() => {
                      setTargetStatus(selectedUser.status || 'ACTIVE');
                      setStatusReason('');
                      setStatusModalOpen(true);
                    }}
                    className="text-[11px] text-brand-600 underline font-semibold ml-1"
                  >
                    Change
                  </button>
                </div>
              </div>
            </div>

            {/* Sub-history Navigation Tabs */}
            <div className="flex gap-2 border-b border-slate-200 pb-2">
              <button
                type="button"
                onClick={() => loadSubHistory(selectedUser.user_id, 'orders')}
                className={`px-3 py-1.5 text-xs font-semibold rounded-lg flex items-center gap-1.5 ${
                  activeTab === 'orders'
                    ? 'bg-brand-50 text-brand-700'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <ShoppingCart className="w-3.5 h-3.5" />
                Submitted Orders
              </button>
              <button
                type="button"
                onClick={() => loadSubHistory(selectedUser.user_id, 'withdrawals')}
                className={`px-3 py-1.5 text-xs font-semibold rounded-lg flex items-center gap-1.5 ${
                  activeTab === 'withdrawals'
                    ? 'bg-brand-50 text-brand-700'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Wallet className="w-3.5 h-3.5" />
                Withdrawal Requests
              </button>
              <button
                type="button"
                onClick={() => loadSubHistory(selectedUser.user_id, 'transactions')}
                className={`px-3 py-1.5 text-xs font-semibold rounded-lg flex items-center gap-1.5 ${
                  activeTab === 'transactions'
                    ? 'bg-brand-50 text-brand-700'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <FileText className="w-3.5 h-3.5" />
                Ledger Entries
              </button>
            </div>

            {/* Sub-history content */}
            {historyLoading ? (
              <div className="py-8 flex justify-center">
                <LoadingSpinner size="sm" text="Loading history..." />
              </div>
            ) : activeTab === 'orders' ? (
              userOrders.length === 0 ? (
                <div className="text-center py-6 text-xs text-slate-400">No submitted orders found.</div>
              ) : (
                <div className="max-h-60 overflow-y-auto space-y-2">
                  {userOrders.map((ord) => (
                    <div key={ord.order_code} className="p-2.5 bg-slate-50 rounded-lg text-xs flex justify-between items-center">
                      <div>
                        <span className="font-mono font-semibold text-slate-800">{ord.order_code}</span>
                        <span className="ml-2 text-slate-500">${ord.order_value_usd || 0} USD</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-900">৳{(ord.reward_amount_bdt || 0).toFixed(2)}</span>
                        {getStatusBadge(ord.status)}
                      </div>
                    </div>
                  ))}
                </div>
              )
            ) : activeTab === 'withdrawals' ? (
              userWithdrawals.length === 0 ? (
                <div className="text-center py-6 text-xs text-slate-400">No withdrawal requests found.</div>
              ) : (
                <div className="max-h-60 overflow-y-auto space-y-2">
                  {userWithdrawals.map((wth) => (
                    <div key={wth.payout_code} className="p-2.5 bg-slate-50 rounded-lg text-xs flex justify-between items-center">
                      <div>
                        <span className="font-mono font-semibold text-slate-800">{wth.payout_code}</span>
                        <span className="ml-2 text-slate-500">{wth.method} ({wth.account_number})</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-900">৳{((wth.amount_minor || 0) / 100).toFixed(2)}</span>
                        <Badge variant={wth.status === 'PAID' ? 'success' : wth.status === 'REJECTED' ? 'danger' : 'warning'} size="sm">
                          {wth.status}
                        </Badge>
                      </div>
                    </div>
                  ))}
                </div>
              )
            ) : (
              userTransactions.length === 0 ? (
                <div className="text-center py-6 text-xs text-slate-400">No ledger transactions found.</div>
              ) : (
                <div className="max-h-60 overflow-y-auto space-y-2">
                  {userTransactions.map((tx) => (
                    <div key={tx.id || Math.random()} className="p-2.5 bg-slate-50 rounded-lg text-xs flex justify-between items-center">
                      <div>
                        <span className="font-semibold text-slate-800 capitalize">{tx.tx_type || 'TX'}</span>
                        <span className="ml-2 text-slate-400 text-[10px]">{tx.created_at || ''}</span>
                        {tx.note && <div className="text-[11px] text-slate-500">{tx.note}</div>}
                      </div>
                      <div className="font-mono font-semibold text-slate-900">
                        {tx.direction === 'CREDIT' ? '+' : '-'}৳{((tx.amount_minor || 0) / 100).toFixed(2)}
                      </div>
                    </div>
                  ))}
                </div>
              )
            )}
          </div>
        </Modal>
      )}

      {/* Account Status Change Modal */}
      {statusModalOpen && selectedUser && (
        <Modal
          isOpen={true}
          onClose={() => setStatusModalOpen(false)}
          title={`Update Standing: User ${selectedUser.user_id}`}
          maxWidth="max-w-md"
        >
          <div className="space-y-4">
            {statusError && (
              <AlertBanner
                variant="error"
                title="Update Error"
                message={statusError}
                onDismiss={() => setStatusError(null)}
              />
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Account Status
              </label>
              <select
                value={targetStatus}
                onChange={(e) => setTargetStatus(e.target.value)}
                className="w-full text-xs rounded-xl border border-slate-200 p-2.5 bg-white text-slate-800 font-medium"
              >
                <option value="ACTIVE">ACTIVE (Full access)</option>
                <option value="SUSPENDED">SUSPENDED (Temporarily restricted)</option>
                <option value="BLOCKED">BLOCKED (Permanent ban)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Reason / Administrative Note (Audited)
              </label>
              <textarea
                rows={3}
                placeholder="Required explanation for status modification..."
                value={statusReason}
                onChange={(e) => setStatusReason(e.target.value)}
                className="w-full text-xs rounded-xl border border-slate-200 p-2.5 focus:ring-2 focus:ring-brand-500 outline-none"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setStatusModalOpen(false)}
                disabled={statusSubmitting}
              >
                Cancel
              </Button>
              <Button
                size="sm"
                variant="primary"
                onClick={handleStatusChangeSubmit}
                disabled={statusSubmitting}
              >
                {statusSubmitting ? 'Updating...' : 'Save Standing'}
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
