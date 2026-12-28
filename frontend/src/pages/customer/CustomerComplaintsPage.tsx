import React, { useEffect, useState } from 'react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { DataTable } from '../../components/ui/DataTable';
import { Pagination } from '../../components/ui/Pagination';
import { apiRequest } from '../../services/api';
import { SAMPLE_COMPLAINTS } from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import { CUSTOMER_COMPLAINT_CATEGORIES, COLLECTOR_COMPLAINT_CATEGORIES } from '../../utils/constants';
import type { ComplaintRecord, PaginatedResponse } from '../../types';
import { formatDate } from '../../utils/geo';

export function ComplaintsPage({ roleType }: { roleType: 'customer' | 'collector' }) {
  const { isPreviewMode } = useAuth();
  const categories =
    roleType === 'collector' ? COLLECTOR_COMPLAINT_CATEGORIES : CUSTOMER_COMPLAINT_CATEGORIES;

  const [list, setList] = useState<ComplaintRecord[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalRecords, setTotalRecords] = useState(0);
  const [category, setCategory] = useState<string>(categories[0]);
  const [subject, setSubject] = useState('');
  const [description, setDescription] = useState('');
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const load = async (targetPage = page) => {
    if (isPreviewMode) {
      setList(SAMPLE_COMPLAINTS);
      setTotalRecords(SAMPLE_COMPLAINTS.length);
      setTotalPages(1);
      return;
    }
    try {
      const res = await apiRequest<PaginatedResponse<ComplaintRecord>>(
        `/complaints?paginated=true&page=${targetPage}&page_size=8`
      );
      setList(res.items);
      setPage(res.page);
      setTotalPages(res.total_pages);
      setTotalRecords(res.total_records);
    } catch {
      setList([]);
    }
  };

  useEffect(() => {
    load(1);
  }, [isPreviewMode]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    if (isPreviewMode) {
      setFeedback('Sample Preview Mode: Complaint validated locally. Connect backend to submit.');
      return;
    }
    setSaving(true);
    try {
      await apiRequest('/complaints', {
        method: 'POST',
        body: JSON.stringify({ category, subject, description }),
      });
      setSubject('');
      setDescription('');
      setFeedback('Complaint submitted and logged for admin review.');
      await load();
    } catch (err: any) {
      setFeedback(err?.message || 'Failed to submit complaint.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Complaints & Issues</h1>
        <p className="text-sm text-eco-muted">
          Two-way reporting helps EcoTrace resolve missed pickups, address mismatches, or unsafe situations.
        </p>
      </div>

      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-eco-dark">Submit a report</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select label="Category" options={categories} value={category} onChange={(e) => setCategory(e.target.value)} />
            <Input label="Subject" required value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Brief summary" />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="cmp-desc" className="block text-sm font-semibold text-eco-dark">
              Description *
            </label>
            <textarea
              id="cmp-desc"
              required
              minLength={8}
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full p-3 rounded-[12px] border border-eco-border text-sm text-eco-dark focus:border-eco-primary focus:outline-none"
              placeholder="Provide details so an admin can investigate quickly..."
            />
          </div>
          {feedback && <p className="text-sm font-semibold text-eco-primary">{feedback}</p>}
          <Button type="submit" loading={saving}>Submit complaint</Button>
        </form>
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-eco-dark">My submitted complaints</h2>
        <DataTable
          data={list}
          rowKey={(r) => r.id}
          emptyMessage="No complaints submitted."
          columns={[
            { key: 'subject', header: 'Subject', render: (r) => <span className="font-semibold">{r.subject}</span> },
            { key: 'category', header: 'Category', render: (r) => r.category },
            { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
            { key: 'resolution', header: 'Resolution', render: (r) => r.resolution_notes || 'Pending review' },
            { key: 'date', header: 'Submitted', render: (r) => formatDate(r.created_at) },
          ]}
        />
        <Pagination
          page={page}
          totalPages={totalPages}
          totalRecords={totalRecords}
          onPageChange={(next) => load(next)}
        />
      </Card>
    </div>
  );
}
