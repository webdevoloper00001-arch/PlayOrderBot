import React from 'react';
import { BarChart3, Download, FileText, Calendar } from 'lucide-react';
import { Card, CardHeader, CardBody } from '../components/common/Card';
import { Button } from '../components/common/Button';

export function ReportsPage() {
  const reports = [
    { title: 'Daily Revenue & Volume Statement', format: 'PDF / CSV', period: 'Daily 00:00 - 23:59', lastRun: 'Today, 06:00' },
    { title: 'User Payout & Withdrawal Audit', format: 'Excel (XLSX)', period: 'Weekly', lastRun: 'Yesterday' },
    { title: 'BDT Reconciliation & Discrepancy Log', format: 'PDF', period: 'Monthly', lastRun: 'Nov 1, 2026' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Financial Reports & Exports</h2>
          <p className="text-xs text-slate-500 mt-1">Generate comprehensive business reports and export audit statements.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {reports.map((r, i) => (
          <Card key={i}>
            <CardBody className="p-5 flex flex-col justify-between h-48">
              <div>
                <div className="p-2 w-fit rounded-lg bg-brand-50 text-brand-600 mb-3">
                  <FileText className="w-5 h-5" />
                </div>
                <h3 className="font-semibold text-slate-900 text-sm">{r.title}</h3>
                <p className="text-xs text-slate-400 mt-1">{r.period} • {r.format}</p>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-between">
                <span className="text-[10px] text-slate-400">Generated: {r.lastRun}</span>
                <Button size="sm" variant="outline" icon={Download}>
                  Export
                </Button>
              </div>
            </CardBody>
          </Card>
        ))}
      </div>
    </div>
  );
}
