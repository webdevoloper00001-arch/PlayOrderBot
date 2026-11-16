import React, { useState } from 'react';
import { Sliders, Save, ShieldAlert, DollarSign } from 'lucide-react';
import { Card, CardHeader, CardBody } from '../components/common/Card';
import { Input } from '../components/common/Input';
import { Button } from '../components/common/Button';

export function SettingsPage() {
  const [minWithdrawal, setMinWithdrawal] = useState('100');
  const [maxWithdrawal, setMaxWithdrawal] = useState('25000');
  const [maintenanceMode, setMaintenanceMode] = useState(false);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">System & Bot Settings</h2>
          <p className="text-xs text-slate-500 mt-1">Configure operational rules, withdrawal bounds, and maintenance modes.</p>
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
      </div>
    </div>
  );
}
