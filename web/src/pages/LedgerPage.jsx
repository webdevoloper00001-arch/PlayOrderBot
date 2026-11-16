import React from 'react';
import { BookOpen, CheckCircle2, ShieldCheck, ArrowDownRight, ArrowUpRight } from 'lucide-react';
import { Card, CardHeader, CardBody } from '../components/common/Card';
import { Table, TableHead, TableBody, TableRow, TableCell } from '../components/common/Table';
import { Badge } from '../components/common/Badge';

export function LedgerPage() {
  const entries = [
    { id: 'TX-4901', account: 'User Balance: @pro_trader', type: 'Credit', amountBDT: 1500, ref: 'Order #ORD-9841', balanceBDT: 3450, time: '10m ago' },
    { id: 'TX-4900', account: 'bKash Merchant Pool', type: 'Debit', amountBDT: 1500, ref: 'Order #ORD-9841 Payment', balanceBDT: 142300, time: '10m ago' },
    { id: 'TX-4899', account: 'User Balance: @topbuyer', type: 'Debit', amountBDT: 2000, ref: 'Withdrawal #WTH-201', balanceBDT: 850, time: '3h ago' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Double-Entry Ledger</h2>
          <p className="text-xs text-slate-500 mt-1">Immutable financial audit ledger ensuring balance consistency.</p>
        </div>
        <div className="flex items-center gap-2 bg-emerald-50 text-emerald-700 px-3 py-1.5 rounded-lg border border-emerald-200 text-xs font-semibold">
          <ShieldCheck className="w-4 h-4 text-emerald-600" />
          <span>Ledger Balanced (Zero Discrepancy)</span>
        </div>
      </div>

      <Card>
        <Table>
          <TableHead>
            <tr>
              <TableCell isHeader>Entry ID</TableCell>
              <TableCell isHeader>Ledger Account</TableCell>
              <TableCell isHeader>Entry Type</TableCell>
              <TableCell isHeader>Amount (BDT)</TableCell>
              <TableCell isHeader>Reference</TableCell>
              <TableCell isHeader>Running Balance</TableCell>
              <TableCell isHeader>Timestamp</TableCell>
            </tr>
          </TableHead>
          <TableBody>
            {entries.map((e) => (
              <TableRow key={e.id}>
                <TableCell className="font-mono text-xs text-slate-500">{e.id}</TableCell>
                <TableCell className="font-medium text-slate-800">{e.account}</TableCell>
                <TableCell>
                  <span className={`inline-flex items-center gap-1 font-semibold text-xs ${
                    e.type === 'Credit' ? 'text-emerald-600' : 'text-slate-600'
                  }`}>
                    {e.type === 'Credit' ? <ArrowUpRight className="w-3.5 h-3.5" /> : <ArrowDownRight className="w-3.5 h-3.5" />}
                    {e.type}
                  </span>
                </TableCell>
                <TableCell className="font-bold text-slate-900">৳{e.amountBDT.toLocaleString()}</TableCell>
                <TableCell className="text-xs text-brand-600">{e.ref}</TableCell>
                <TableCell className="font-mono text-xs text-slate-700">৳{e.balanceBDT.toLocaleString()}</TableCell>
                <TableCell className="text-xs text-slate-400">{e.time}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
