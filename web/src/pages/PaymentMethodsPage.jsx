import React from 'react';
import { CreditCard, CheckCircle2, AlertTriangle, Plus } from 'lucide-react';
import { Card, CardHeader, CardBody } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';

export function PaymentMethodsPage() {
  const methods = [
    { id: 'bkash_merchant', name: 'bKash Merchant Gateway', type: 'Automated Checkout', status: 'active', fee: '1.5%' },
    { id: 'nagad_personal', name: 'Nagad Personal / Manual Send', type: 'Manual Reference Code', status: 'active', fee: '0.0%' },
    { id: 'rocket_manual', name: 'DBBL Rocket', type: 'Manual Reference Code', status: 'active', fee: '0.0%' },
    { id: 'upay_manual', name: 'Upay P2P', type: 'Manual Reference Code', status: 'maintenance', fee: '0.0%' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Payment Gateways & Methods</h2>
          <p className="text-xs text-slate-500 mt-1">Configure automated & manual payment collection rails in Bangladesh.</p>
        </div>
        <Button size="sm" icon={Plus}>Add Method</Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {methods.map((m) => (
          <Card key={m.id}>
            <CardBody className="p-5">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-semibold text-slate-900 text-sm">{m.name}</h3>
                  <p className="text-xs text-slate-500 mt-0.5">{m.type}</p>
                </div>
                <Badge variant={m.status === 'active' ? 'success' : 'warning'} dot>
                  {m.status}
                </Badge>
              </div>

              <div className="mt-4 pt-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                <span>Transaction Processing Fee: <strong className="text-slate-700">{m.fee}</strong></span>
                <Button size="sm" variant="ghost">Configure</Button>
              </div>
            </CardBody>
          </Card>
        ))}
      </div>
    </div>
  );
}
