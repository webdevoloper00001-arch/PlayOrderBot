import React, { useState } from 'react';
import { Megaphone, Send, Users, ShieldAlert } from 'lucide-react';
import { Card, CardHeader, CardBody } from '../components/common/Card';
import { Button } from '../components/common/Button';
import { Badge } from '../components/common/Badge';

export function BroadcastPage() {
  const [target, setTarget] = useState('all');
  const [message, setMessage] = useState('');

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Telegram Broadcast</h2>
          <p className="text-xs text-slate-500 mt-1">Send mass announcements, maintenance notices, and promotions via bot.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-4">
          <Card>
            <CardHeader title="Compose Announcement" subtitle="Supports Telegram markdown and HTML formatting" />
            <CardBody className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Target Audience
                </label>
                <div className="flex gap-2">
                  {[
                    { id: 'all', label: 'All Users (~1,420)' },
                    { id: 'active', label: 'Active Buyers Only' },
                    { id: 'admins', label: 'Admins Only (Test)' },
                  ].map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setTarget(t.id)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                        target === t.id
                          ? 'bg-brand-50 border-brand-300 text-brand-700 font-semibold'
                          : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Message Content
                </label>
                <textarea
                  rows={6}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Write announcement text here..."
                  className="w-full rounded-lg border border-slate-300 p-3 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 focus:outline-none"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button variant="outline" size="sm">Send Test to Self</Button>
                <Button size="sm" icon={Send} disabled={!message.trim()}>
                  Dispatch Broadcast
                </Button>
              </div>
            </CardBody>
          </Card>
        </div>

        <div>
          <Card>
            <CardHeader title="Safety Protocol" subtitle="Rate-limits & Telegram compliance" />
            <CardBody className="text-xs text-slate-600 space-y-3">
              <div className="p-3 bg-amber-50 rounded-lg border border-amber-200 text-amber-900">
                <p className="font-semibold mb-1">Telegram Flood Control</p>
                <p>Broadcasts are throttled to a maximum of 30 messages/second to prevent bot account suspensions.</p>
              </div>
              <p>Opt-out commands and blocked bot users are automatically purged from active broadcast targets.</p>
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}
