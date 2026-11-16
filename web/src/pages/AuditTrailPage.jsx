import React from 'react';
import { History, Shield, Filter } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Table, TableHead, TableBody, TableRow, TableCell } from '../components/common/Table';
import { Badge } from '../components/common/Badge';

export function AuditTrailPage() {
  const auditLogs = [
    { id: 'LOG-771', admin: 'Zubair (@zubair)', action: 'Approved Withdrawal #WTH-201 (৳2,000)', ip: '103.114.***.***', time: '3h ago', severity: 'info' },
    { id: 'LOG-770', admin: 'System Worker', action: 'Settled Order #ORD-9840 via bKash IPN', ip: 'internal', time: '4h ago', severity: 'info' },
    { id: 'LOG-769', admin: 'Security Guard', action: 'Blocked duplicate replay attempt for non-admin user', ip: '202.4.***.***', time: '6h ago', severity: 'warning' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Security Audit Trail</h2>
          <p className="text-xs text-slate-500 mt-1">Immutable audit logs of administrative actions and security events.</p>
        </div>
      </div>

      <Card>
        <Table>
          <TableHead>
            <tr>
              <TableCell isHeader>Event ID</TableCell>
              <TableCell isHeader>Actor</TableCell>
              <TableCell isHeader>Action Taken</TableCell>
              <TableCell isHeader>Origin / IP</TableCell>
              <TableCell isHeader>Timestamp</TableCell>
              <TableCell isHeader>Severity</TableCell>
            </tr>
          </TableHead>
          <TableBody>
            {auditLogs.map((log) => (
              <TableRow key={log.id}>
                <TableCell className="font-mono text-xs text-slate-500">{log.id}</TableCell>
                <TableCell className="font-medium text-slate-900">{log.admin}</TableCell>
                <TableCell className="text-xs text-slate-700">{log.action}</TableCell>
                <TableCell className="font-mono text-xs text-slate-400">{log.ip}</TableCell>
                <TableCell className="text-xs text-slate-500">{log.time}</TableCell>
                <TableCell>
                  <Badge variant={log.severity === 'warning' ? 'warning' : 'neutral'}>
                    {log.severity}
                  </Badge>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
