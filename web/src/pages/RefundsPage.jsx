import React from 'react';
import { RotateCcw, AlertCircle } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Table, TableHead, TableBody, TableRow, TableCell } from '../components/common/Table';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';

export function RefundsPage() {
  const disputes = [
    { id: 'DSP-102', orderId: 'ORD-9838', user: '@anon_99', reason: 'Incorrect voucher code received', amountBDT: 1200, status: 'in_review', date: 'Yesterday' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Refunds & Disputes</h2>
          <p className="text-xs text-slate-500 mt-1">Review customer disputes and issue manual balance adjustments.</p>
        </div>
      </div>

      <Card>
        <Table>
          <TableHead>
            <tr>
              <TableCell isHeader>Case ID</TableCell>
              <TableCell isHeader>Related Order</TableCell>
              <TableCell isHeader>User</TableCell>
              <TableCell isHeader>Reason Claim</TableCell>
              <TableCell isHeader>Claimed Amount</TableCell>
              <TableCell isHeader>Status</TableCell>
              <TableCell isHeader className="text-right">Actions</TableCell>
            </tr>
          </TableHead>
          <TableBody>
            {disputes.map((d) => (
              <TableRow key={d.id}>
                <TableCell className="font-mono text-xs text-slate-900">{d.id}</TableCell>
                <TableCell className="font-mono text-xs text-brand-600">{d.orderId}</TableCell>
                <TableCell>{d.user}</TableCell>
                <TableCell className="text-xs text-slate-700">{d.reason}</TableCell>
                <TableCell className="font-bold text-slate-900">৳{d.amountBDT.toLocaleString()} BDT</TableCell>
                <TableCell>
                  <Badge variant="warning" dot>Under Review</Badge>
                </TableCell>
                <TableCell className="text-right">
                  <div className="inline-flex gap-2">
                    <Button size="sm" variant="primary">Approve Refund</Button>
                    <Button size="sm" variant="outline">Dismiss</Button>
                  </div>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
