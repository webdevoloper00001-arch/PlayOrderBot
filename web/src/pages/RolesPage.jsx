import React from 'react';
import { ShieldCheck, UserPlus, Key } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Table, TableHead, TableBody, TableRow, TableCell } from '../components/common/Table';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';

export function RolesPage() {
  const admins = [
    { id: 1815918735, name: 'Zubair (Owner)', role: 'Super Admin', permissions: 'Full System Access', status: 'active' },
    { id: 987654321, name: 'Support Operator A', role: 'Support Agent', permissions: 'Orders & Disputes Only', status: 'active' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Admin Roles & Permissions (RBAC)</h2>
          <p className="text-xs text-slate-500 mt-1">Manage privileged administrator accounts and granular role scopes.</p>
        </div>
        <Button size="sm" icon={UserPlus}>Add Admin</Button>
      </div>

      <Card>
        <Table>
          <TableHead>
            <tr>
              <TableCell isHeader>Telegram User ID</TableCell>
              <TableCell isHeader>Admin Name</TableCell>
              <TableCell isHeader>Assigned Role</TableCell>
              <TableCell isHeader>Scope</TableCell>
              <TableCell isHeader>Status</TableCell>
              <TableCell isHeader className="text-right">Actions</TableCell>
            </tr>
          </TableHead>
          <TableBody>
            {admins.map((a) => (
              <TableRow key={a.id}>
                <TableCell className="font-mono text-xs text-slate-500">{a.id}</TableCell>
                <TableCell className="font-semibold text-slate-900">{a.name}</TableCell>
                <TableCell>
                  <Badge variant={a.role === 'Super Admin' ? 'primary' : 'neutral'}>
                    {a.role}
                  </Badge>
                </TableCell>
                <TableCell className="text-xs text-slate-600">{a.permissions}</TableCell>
                <TableCell>
                  <Badge variant="success" dot>{a.status}</Badge>
                </TableCell>
                <TableCell className="text-right">
                  <Button size="sm" variant="ghost">Edit Role</Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
