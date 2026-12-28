import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Modal } from '../../components/ui/Modal';
import { Pagination } from '../../components/ui/Pagination';
import { Select } from '../../components/ui/Select';
import { StatCard } from '../../components/ui/StatCard';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { DataTable } from '../../components/ui/DataTable';
import { ErrorState, LoadingSpinner } from '../../components/ui/States';
import { apiRequest } from '../../services/api';
import {
  SAMPLE_ALERTS,
  SAMPLE_COMPLAINTS,
  SAMPLE_IMPACT,
  SAMPLE_PICKUPS,
} from '../../services/samplePreviewData';
import { useAuth } from '../../hooks/useAuth';
import type {
  ComplaintRecord,
  ImpactDashboardData,
  PaginatedResponse,
  PickupRequestRecord,
  SafetyAlertRecord,
  UserRole,
} from '../../types';
import { formatDate, formatDateTime } from '../../utils/geo';

export function AdminRequestsPage() {
  const { isPreviewMode } = useAuth();
  const [requests, setRequests] = useState<PickupRequestRecord[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalRecords, setTotalRecords] = useState(0);
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [photoPreviewUrl, setPhotoPreviewUrl] = useState<string | null>(null);

  const load = async (targetPage = page) => {
    if (isPreviewMode) {
      setRequests(SAMPLE_PICKUPS);
      setTotalRecords(SAMPLE_PICKUPS.length);
      setTotalPages(1);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<PaginatedResponse<PickupRequestRecord>>(
        `/admin/requests?paginated=true&page=${targetPage}&page_size=15`
      );
      setRequests(res.items);
      setPage(res.page);
      setTotalPages(res.total_pages);
      setTotalRecords(res.total_records);
    } catch (err: any) {
      setError(err?.message || 'Failed to load pickup requests.');
      setRequests([]);
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => {
    load(1);
  }, [isPreviewMode]);

  const viewPhoto = async (pickupId: string) => {
    setError(null);
    try {
      const res = await apiRequest<{ signed_url: string }>(`/files/signed-url?pickup_id=${encodeURIComponent(pickupId)}`);
      setPhotoPreviewUrl(res.signed_url);
    } catch (err: any) {
      setError(err?.message || 'Could not load private photo.');
    }
  };

  const act = async (id: string, action: 'approve' | 'reject') => {
    if (isPreviewMode) {
      setFeedback(`Sample Preview: '${action}' action validated locally.`);
      return;
    }
    setError(null);
    try {
      await apiRequest(`/admin/pickups/${id}/${action}`, {
        method: 'POST',
        body: action === 'reject' ? JSON.stringify({ reason: 'Rejected after admin review' }) : undefined,
      });
      setFeedback(`Request ${action}d.`);
      await load(page);
    } catch (err: any) {
      setError(err?.message || 'Action failed.');
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Pickup Requests</h1>
      {feedback && <div className="p-3 rounded-[12px] bg-[#E5F7ED] text-eco-primary text-sm font-semibold">{feedback}</div>}
      {error && <ErrorState message={error} onRetry={() => load(page)} />}
      <Card>
        {loading ? (
          <LoadingSpinner label="Loading requests..." />
        ) : (
          <>
            <DataTable
              data={requests}
              rowKey={(r) => r.id}
              columns={[
                { key: 'code', header: 'Code', render: (r) => <span className="font-bold text-eco-primary">{r.request_code}</span> },
                { key: 'item', header: 'Item', render: (r) => `${r.item_name} (${r.category})` },
                { key: 'city', header: 'City', render: (r) => r.city },
                { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
                { key: 'validation', header: 'Validation', render: (r) => <StatusBadge status={r.validation_status} /> },
                {
                  key: 'actions',
                  header: 'Actions',
                  render: (r) => (
                    <div className="flex flex-wrap gap-2">
                      {r.photo_url && !isPreviewMode && (
                        <Button size="sm" variant="outline" onClick={() => viewPhoto(r.id)}>Photo</Button>
                      )}
                      {['pending', 'needs_review', 'assignment_failed'].includes(r.status) ? (
                        <>
                          <Button size="sm" onClick={() => act(r.id, 'approve')}>Approve</Button>
                          <Button size="sm" variant="outline" onClick={() => act(r.id, 'reject')}>Reject</Button>
                        </>
                      ) : (
                        <span className="text-xs text-eco-muted self-center">Auto-managed</span>
                      )}
                    </div>
                  ),
                },
              ]}
            />
            <Pagination page={page} totalPages={totalPages} totalRecords={totalRecords} onPageChange={(next) => load(next)} />
          </>
        )}
      </Card>

      <Modal open={Boolean(photoPreviewUrl)} onClose={() => setPhotoPreviewUrl(null)} title="Uploaded Item Photo (Private Signed URL)">
        {photoPreviewUrl && (
          <img src={photoPreviewUrl} alt="Pickup item" className="w-full rounded-[12px] border border-eco-border max-h-[60vh] object-contain" />
        )}
      </Modal>
    </div>
  );
}

export function AdminCollectorsPage() {
  const { isPreviewMode } = useAuth();
  const [rows, setRows] = useState<any[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [userPage, setUserPage] = useState(1);
  const [userTotalPages, setUserTotalPages] = useState(1);
  const [userTotalRecords, setUserTotalRecords] = useState(0);
  const [loadingUsers, setLoadingUsers] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [editingUser, setEditingUser] = useState<any | null>(null);
  const [editName, setEditName] = useState('');
  const [editPhone, setEditPhone] = useState('');
  const [editRole, setEditRole] = useState<UserRole>('customer');
  const [editApproved, setEditApproved] = useState(true);
  const [savingEdit, setSavingEdit] = useState(false);

  const load = async (targetUserPage = userPage) => {
    if (isPreviewMode) {
      setRows([
        {
          user_id: 'c1',
          full_name: 'Arjun Kumar (Sample)',
          service_city: 'Chennai',
          vehicle_type: 'ev_van',
          is_approved: true,
          is_available: true,
          active_workload: 1,
          max_capacity: 8,
          rating: 4.9,
        },
      ]);
      setUsers([
        { id: 'c1', email: 'collector.preview@ecotrace.local', full_name: 'Arjun Kumar (Sample)', role: 'collector', is_active: true, is_approved: true },
      ]);
      setUserTotalRecords(1);
      setUserTotalPages(1);
      return;
    }
    setLoadingUsers(true);
    setErrMsg(null);
    try {
      const [cols, pagedUsers] = await Promise.all([
        apiRequest<any[]>('/admin/collectors'),
        apiRequest<PaginatedResponse<any>>(`/admin/users?paginated=true&page=${targetUserPage}&page_size=10`),
      ]);
      setRows(cols);
      setUsers(pagedUsers.items);
      setUserPage(pagedUsers.page);
      setUserTotalPages(pagedUsers.total_pages);
      setUserTotalRecords(pagedUsers.total_records);
    } catch (err: any) {
      setErrMsg(err?.message || 'Failed to load collectors or users.');
    } finally {
      setLoadingUsers(false);
    }
  };

  useEffect(() => {
    load(1);
  }, [isPreviewMode]);

  const approveCollector = async (userId: string) => {
    if (isPreviewMode) return;
    setErrMsg(null);
    try {
      await apiRequest(`/admin/collectors/${userId}/approve`, { method: 'POST' });
      setMsg('Collector approved and eligible for auto-assignment.');
      await load(userPage);
    } catch (err: any) {
      setErrMsg(err?.message || 'Approval failed.');
    }
  };

  const toggleUserActive = async (userId: string) => {
    if (isPreviewMode) return;
    setErrMsg(null);
    try {
      const res = await apiRequest<{ is_active: boolean }>(`/admin/users/${userId}/toggle-active`, { method: 'POST' });
      setMsg(`User status updated: ${res.is_active ? 'Active' : 'Deactivated'}.`);
      await load(userPage);
    } catch (err: any) {
      setErrMsg(err?.message || 'Could not update user status.');
    }
  };

  const openEditModal = (u: any) => {
    setEditingUser(u);
    setEditName(u.full_name || '');
    setEditPhone(u.phone || '');
    setEditRole(u.role as UserRole);
    setEditApproved(Boolean(u.is_approved));
  };

  const saveEditUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingUser || isPreviewMode) {
      setEditingUser(null);
      return;
    }
    setSavingEdit(true);
    setErrMsg(null);
    try {
      await apiRequest(`/admin/users/${editingUser.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          full_name: editName,
          phone: editPhone || null,
          role: editRole,
          is_approved: editApproved,
        }),
      });
      setMsg(`Updated user ${editingUser.email}.`);
      setEditingUser(null);
      await load(userPage);
    } catch (err: any) {
      setErrMsg(err?.message || 'Could not update user.');
    } finally {
      setSavingEdit(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Collectors & User Management</h1>
      {msg && <div className="p-3 rounded-[12px] bg-[#E5F7ED] text-eco-primary text-sm font-semibold">{msg}</div>}
      {errMsg && <ErrorState message={errMsg} onRetry={() => load(userPage)} />}
      <Card className="space-y-3">
        <h2 className="text-lg font-bold text-eco-dark">Collector Fleet</h2>
        <DataTable
          data={rows}
          rowKey={(r) => r.user_id}
          columns={[
            { key: 'name', header: 'Collector', render: (r) => <span className="font-bold">{r.full_name}</span> },
            { key: 'city', header: 'Service City', render: (r) => r.service_city },
            { key: 'vehicle', header: 'Vehicle', render: (r) => r.vehicle_type },
            { key: 'workload', header: 'Workload', render: (r) => `${r.active_workload} / ${r.max_capacity}` },
            { key: 'avail', header: 'Availability', render: (r) => <StatusBadge status={r.is_available ? 'accepted' : 'rejected'} /> },
            {
              key: 'approval',
              header: 'Approval',
              render: (r) =>
                r.is_approved ? (
                  <StatusBadge status="verified" />
                ) : (
                  <Button size="sm" onClick={() => approveCollector(r.user_id)}>
                    Approve
                  </Button>
                ),
            },
          ]}
        />
      </Card>

      <Card className="space-y-3">
        <h2 className="text-lg font-bold text-eco-dark">Registered Users</h2>
        {loadingUsers ? (
          <LoadingSpinner label="Loading users..." />
        ) : (
          <>
            <DataTable
              data={users}
              rowKey={(u) => u.id}
              columns={[
                { key: 'name', header: 'User', render: (u) => <div><p className="font-bold">{u.full_name}</p><p className="text-xs text-eco-muted">{u.email}</p></div> },
                { key: 'role', header: 'Role', render: (u) => <span className="capitalize font-semibold">{u.role}</span> },
                { key: 'approved', header: 'Approved', render: (u) => <StatusBadge status={u.is_approved ? 'verified' : 'pending_verification'} /> },
                { key: 'active', header: 'Account', render: (u) => <StatusBadge status={u.is_active ? 'accepted' : 'rejected'} /> },
                {
                  key: 'act',
                  header: 'Actions',
                  render: (u) => (
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" variant="outline" onClick={() => openEditModal(u)}>
                        Edit
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => toggleUserActive(u.id)}>
                        {u.is_active ? 'Deactivate' : 'Activate'}
                      </Button>
                    </div>
                  ),
                },
              ]}
            />
            <Pagination page={userPage} totalPages={userTotalPages} totalRecords={userTotalRecords} onPageChange={(next) => load(next)} />
          </>
        )}
      </Card>

      <Modal open={Boolean(editingUser)} onClose={() => setEditingUser(null)} title={`Edit User: ${editingUser?.email || ''}`}>
        <form onSubmit={saveEditUser} className="space-y-4">
          <Input label="Full name" required value={editName} onChange={(e) => setEditName(e.target.value)} />
          <Input label="Phone" value={editPhone} onChange={(e) => setEditPhone(e.target.value)} />
          <Select
            label="Role"
            value={editRole}
            onChange={(e) => setEditRole(e.target.value as UserRole)}
            options={[
              { value: 'customer', label: 'Customer' },
              { value: 'collector', label: 'Collector' },
              { value: 'recycler', label: 'Authorized Recycler' },
              { value: 'admin', label: 'Admin' },
            ]}
          />
          <label className="flex items-center gap-2 text-sm font-semibold text-eco-dark">
            <input
              type="checkbox"
              checked={editApproved}
              onChange={(e) => setEditApproved(e.target.checked)}
              className="rounded border-eco-border"
            />
            Account approved for operational access
          </label>
          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="outline" onClick={() => setEditingUser(null)}>Cancel</Button>
            <Button type="submit" loading={savingEdit}>Save changes</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export function AdminRecyclersPage() {
  const { isPreviewMode } = useAuth();
  const [recyclers, setRecyclers] = useState<any[]>([]);
  const [certs, setCerts] = useState<any[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [newEmail, setNewEmail] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newName, setNewName] = useState('');
  const [facilityName, setFacilityName] = useState('');
  const [licenseNo, setLicenseNo] = useState('');
  const [city, setCity] = useState('Chennai');
  const [address, setAddress] = useState('');

  const load = async () => {
    if (isPreviewMode) {
      setRecyclers([
        { id: 'r1', facility_name: 'GreenLoop Ambattur (Sample)', authorization_license_no: 'TNPCB-EW-2025-041', service_city: 'Chennai', is_authorized: true },
      ]);
      setCerts([
        { id: 'ct1', certificate_number: 'CERT-DEMO8821', file_name: 'sample_cert.pdf', status: 'pending_verification', processing_method: 'Material Recovery' },
      ]);
      return;
    }
    const [r, c] = await Promise.all([
      apiRequest<any[]>('/admin/recyclers').catch(() => []),
      apiRequest<any[]>('/admin/certificates').catch(() => []),
    ]);
    setRecyclers(r);
    setCerts(c);
  };

  useEffect(() => {
    load();
  }, [isPreviewMode]);

  const authorizeFacility = async (id: string) => {
    if (isPreviewMode) return;
    await apiRequest(`/admin/recyclers/${id}/authorize`, { method: 'POST' });
    setMsg('Recycler facility authorized.');
    await load();
  };

  const provisionRecycler = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isPreviewMode) {
      setMsg('Sample Preview: Recycler provisioning requires live Admin backend.');
      return;
    }
    try {
      await apiRequest('/admin/recyclers', {
        method: 'POST',
        body: JSON.stringify({
          email: newEmail,
          password: newPassword,
          full_name: newName,
          facility_name: facilityName,
          authorization_license_no: licenseNo,
          service_city: city,
          address,
        }),
      });
      setNewEmail('');
      setNewPassword('');
      setNewName('');
      setFacilityName('');
      setLicenseNo('');
      setAddress('');
      setMsg('Authorized recycler facility provisioned.');
      await load();
    } catch (err: any) {
      setMsg(err?.message || 'Failed to provision recycler.');
    }
  };

  const verifyCert = async (id: string, decision: 'verified' | 'rejected') => {
    if (isPreviewMode) {
      setMsg(`Sample Preview: Only Admin can mark certificate '${decision}'.`);
      return;
    }
    await apiRequest(`/admin/certificates/${id}/verify`, {
      method: 'POST',
      body: JSON.stringify({ decision, verification_notes: `Reviewed by Admin (${decision})` }),
    });
    setMsg(`Certificate ${decision}.`);
    await load();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Recyclers & Certificate Verification</h1>
      {msg && <div className="p-3 rounded-[12px] bg-[#E5F7ED] text-eco-primary text-sm font-semibold">{msg}</div>}

      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-eco-dark">Provision Authorized Recycler</h2>
        <form onSubmit={provisionRecycler} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input required placeholder="Contact Name" value={newName} onChange={(e) => setNewName(e.target.value)} className="h-10 px-3 rounded-[12px] border border-eco-border text-sm" />
          <input required type="email" placeholder="Recycler Email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} className="h-10 px-3 rounded-[12px] border border-eco-border text-sm" />
          <input required type="password" minLength={8} placeholder="Temp Password (8+ chars)" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="h-10 px-3 rounded-[12px] border border-eco-border text-sm" />
          <input required placeholder="Facility Name" value={facilityName} onChange={(e) => setFacilityName(e.target.value)} className="h-10 px-3 rounded-[12px] border border-eco-border text-sm" />
          <input required placeholder="License Number" value={licenseNo} onChange={(e) => setLicenseNo(e.target.value)} className="h-10 px-3 rounded-[12px] border border-eco-border text-sm" />
          <input required placeholder="City" value={city} onChange={(e) => setCity(e.target.value)} className="h-10 px-3 rounded-[12px] border border-eco-border text-sm" />
          <input required placeholder="Facility Address" value={address} onChange={(e) => setAddress(e.target.value)} className="sm:col-span-2 h-10 px-3 rounded-[12px] border border-eco-border text-sm" />
          <Button type="submit" size="sm">Provision Recycler</Button>
        </form>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-lg font-bold text-eco-dark">Authorized Facilities</h2>
        <DataTable
          data={recyclers}
          rowKey={(r) => r.id}
          columns={[
            { key: 'name', header: 'Facility', render: (r) => <span className="font-bold">{r.facility_name}</span> },
            { key: 'license', header: 'License No', render: (r) => r.authorization_license_no },
            { key: 'city', header: 'City', render: (r) => r.service_city },
            {
              key: 'auth',
              header: 'Authorization',
              render: (r) =>
                r.is_authorized ? (
                  <StatusBadge status="verified" />
                ) : (
                  <Button size="sm" onClick={() => authorizeFacility(r.id)}>Authorize</Button>
                ),
            },
          ]}
        />
      </Card>
      <Card className="space-y-3">
        <h2 className="text-lg font-bold text-eco-dark">Certificate Verification Queue</h2>
        <DataTable
          data={certs}
          rowKey={(r) => r.id}
          columns={[
            { key: 'num', header: 'Cert #', render: (r) => <span className="font-bold text-eco-primary">{r.certificate_number}</span> },
            { key: 'file', header: 'File', render: (r) => r.file_name },
            { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
            {
              key: 'action',
              header: 'Verify',
              render: (r) =>
                r.status !== 'verified' ? (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => verifyCert(r.id, 'verified')}>Verify</Button>
                    <Button size="sm" variant="outline" onClick={() => verifyCert(r.id, 'rejected')}>Reject</Button>
                  </div>
                ) : (
                  <span className="text-xs text-eco-primary font-semibold">Verified</span>
                ),
            },
          ]}
        />
      </Card>
    </div>
  );
}

export function AdminComplaintsPage() {
  const { isPreviewMode } = useAuth();
  const [rows, setRows] = useState<ComplaintRecord[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalRecords, setTotalRecords] = useState(0);

  const load = async (targetPage = page) => {
    if (isPreviewMode) {
      setRows(SAMPLE_COMPLAINTS);
      setTotalRecords(SAMPLE_COMPLAINTS.length);
      setTotalPages(1);
      return;
    }
    apiRequest<PaginatedResponse<ComplaintRecord>>(`/complaints?paginated=true&page=${targetPage}&page_size=15`)
      .then((res) => {
        setRows(res.items);
        setPage(res.page);
        setTotalPages(res.total_pages);
        setTotalRecords(res.total_records);
      })
      .catch(() => setRows([]));
  };
  useEffect(() => {
    load(1);
  }, [isPreviewMode]);

  const resolve = async (id: string) => {
    if (isPreviewMode) return;
    await apiRequest(`/admin/complaints/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: 'resolved', resolution_notes: 'Investigated and resolved by admin.' }),
    });
    await load(page);
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Complaints Management</h1>
      <Card>
        <DataTable
          data={rows}
          rowKey={(r) => r.id}
          columns={[
            { key: 'subj', header: 'Subject', render: (r) => <span className="font-bold">{r.subject}</span> },
            { key: 'role', header: 'Reporter', render: (r) => <span className="capitalize">{r.reporter_role}</span> },
            { key: 'cat', header: 'Category', render: (r) => r.category },
            { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
            {
              key: 'act',
              header: 'Action',
              render: (r) =>
                r.status !== 'resolved' ? (
                  <Button size="sm" onClick={() => resolve(r.id)}>Mark resolved</Button>
                ) : (
                  <span className="text-xs text-eco-muted">Closed</span>
                ),
            },
          ]}
        />
        <Pagination page={page} totalPages={totalPages} totalRecords={totalRecords} onPageChange={(next) => load(next)} />
      </Card>
    </div>
  );
}

export function AdminSafetyAlertsPage() {
  const { isPreviewMode } = useAuth();
  const [rows, setRows] = useState<SafetyAlertRecord[]>([]);

  const load = async () => {
    if (isPreviewMode) {
      setRows(SAMPLE_ALERTS);
      return;
    }
    apiRequest<SafetyAlertRecord[]>('/admin/safety-alerts').then(setRows).catch(() => setRows([]));
  };
  useEffect(() => {
    load();
  }, [isPreviewMode]);

  const resolve = async (id: string) => {
    if (isPreviewMode) return;
    await apiRequest(`/admin/safety-alerts/${id}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ resolution_notes: 'Contacted collector and verified safety.' }),
    });
    await load();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Safety & SOS Alerts</h1>
      <Card>
        <DataTable
          data={rows}
          rowKey={(r) => r.id}
          columns={[
            { key: 'type', header: 'Type', render: (r) => <StatusBadge status={r.alert_type} /> },
            { key: 'msg', header: 'Message', render: (r) => r.message },
            { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
            { key: 'time', header: 'Created', render: (r) => formatDateTime(r.created_at) },
            {
              key: 'act',
              header: 'Action',
              render: (r) =>
                r.status === 'open' ? (
                  <Button size="sm" onClick={() => resolve(r.id)}>Resolve</Button>
                ) : (
                  <span className="text-xs text-eco-muted">Resolved</span>
                ),
            },
          ]}
        />
      </Card>
    </div>
  );
}

export function AdminBulkPickupPage() {
  const { isPreviewMode } = useAuth();
  const [groups, setGroups] = useState<any[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    if (isPreviewMode) {
      setGroups([
        {
          id: 'bg1',
          group_code: 'GRP-DEMO01',
          city: 'Chennai',
          category_group: 'IT & Computing',
          preferred_date: '2026-12-27',
          preferred_time_slot: '11:00 - 13:00',
          distance_threshold_km: 2.0,
          estimated_route_distance_km: 1.4,
          total_quantity: 4,
          status: 'suggested',
          members: [{ request_code: 'ECO-A49F12' }, { request_code: 'ECO-F88D11' }],
        },
      ]);
      return;
    }
    apiRequest<any[]>('/admin/bulk-groups').then(setGroups).catch(() => setGroups([]));
  };
  useEffect(() => {
    load();
  }, [isPreviewMode]);

  const generate = async () => {
    if (isPreviewMode) {
      setMsg('Sample Preview: Bulk clustering runs server-side using Haversine threshold (2 km default).');
      return;
    }
    const res = await apiRequest<{ created_count: number }>('/admin/bulk-groups/generate', {
      method: 'POST',
      body: JSON.stringify({ distance_threshold_km: 2.0 }),
    });
    setMsg(`Generated ${res.created_count} bulk route group(s).`);
    await load();
  };

  const approveGroup = async (id: string) => {
    if (isPreviewMode) return;
    await apiRequest(`/admin/bulk-groups/${id}/approve`, { method: 'POST', body: JSON.stringify({}) });
    setMsg('Bulk pickup group approved.');
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Bulk Pickup Optimization</h1>
          <p className="text-sm text-eco-muted">Groups nearby compatible requests (2 km default) without exposing customer PII between customers.</p>
        </div>
        <Button onClick={generate}>Generate suggested groups</Button>
      </div>
      {msg && <div className="p-3 rounded-[12px] bg-[#E5F7ED] text-eco-primary text-sm font-semibold">{msg}</div>}
      <Card>
        <DataTable
          data={groups}
          rowKey={(g) => g.id}
          emptyMessage="No suggested bulk pickup groups yet."
          columns={[
            { key: 'code', header: 'Group', render: (g) => <span className="font-bold text-eco-primary">{g.group_code}</span> },
            { key: 'city', header: 'City / Category', render: (g) => `${g.city} · ${g.category_group}` },
            { key: 'date', header: 'Slot', render: (g) => `${formatDate(g.preferred_date)} (${g.preferred_time_slot})` },
            { key: 'dist', header: 'Est. Route', render: (g) => `${g.estimated_route_distance_km} km` },
            { key: 'qty', header: 'Total Qty', render: (g) => g.total_quantity },
            { key: 'status', header: 'Status', render: (g) => <StatusBadge status={g.status} /> },
            {
              key: 'act',
              header: 'Action',
              render: (g) =>
                g.status === 'suggested' ? (
                  <Button size="sm" onClick={() => approveGroup(g.id)}>Approve</Button>
                ) : (
                  <span className="text-xs text-eco-muted">Approved</span>
                ),
            },
          ]}
        />
      </Card>
    </div>
  );
}

export function AdminReportsPage() {
  const { isPreviewMode } = useAuth();
  const [impact, setImpact] = useState<ImpactDashboardData | null>(null);

  useEffect(() => {
    if (isPreviewMode) {
      setImpact(SAMPLE_IMPACT);
      return;
    }
    apiRequest<ImpactDashboardData>('/dashboard/impact').then(setImpact).catch(() => setImpact(null));
  }, [isPreviewMode]);

  if (!impact) {
    return <Card><p className="text-sm text-eco-muted">Loading impact analytics...</p></Card>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Environmental Impact Reports</h1>
        <p className="text-xs text-eco-muted mt-1">{impact.impact_estimate_note}</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <StatCard title="Collected items" value={impact.total_collected_items} />
        <StatCard title="Verified processed" value={impact.verified_processed_items} accent="green" />
        <StatCard title="Verified actual weight" value={`${impact.verified_actual_weight_kg} kg`} subtitle={`Unverified: ${impact.unverified_measured_weight_kg} kg`} />
        <StatCard title="Est. CO2 avoided" value={`${impact.estimated_co2_avoided_kg} kg`} subtitle="ESTIMATE (documented factor)" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="space-y-4">
          <h2 className="text-lg font-bold text-eco-dark">Monthly Collection</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={impact.monthly_collection}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E3EBE6" />
                <XAxis dataKey="month" stroke="#56685F" fontSize={12} />
                <YAxis stroke="#56685F" fontSize={12} />
                <Tooltip />
                <Bar dataKey="count" fill="#0F7A4F" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-bold text-eco-dark">By E-Waste Category</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={impact.by_category}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E3EBE6" />
                <XAxis dataKey="category" stroke="#56685F" fontSize={11} />
                <YAxis stroke="#56685F" fontSize={12} />
                <Tooltip />
                <Bar dataKey="count" fill="#B7F36B" stroke="#0B2E22" strokeWidth={1} radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  );
}

export function AdminAuditLogsPage() {
  const { isPreviewMode } = useAuth();
  const [logs, setLogs] = useState<any[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalRecords, setTotalRecords] = useState(0);

  const loadLogs = (targetPage = page) => {
    if (isPreviewMode) {
      const sample = [
        { id: 'l1', action: 'collector_assigned', actor_role: 'system', entity_type: 'assignment', created_at: '2026-12-24T09:16:00Z' },
        { id: 'l2', action: 'handover_otp_verified', actor_role: 'collector', entity_type: 'handover', created_at: '2026-12-22T14:32:00Z' },
      ];
      setLogs(sample);
      setTotalRecords(sample.length);
      setTotalPages(1);
      return;
    }
    apiRequest<PaginatedResponse<any>>(`/admin/audit-logs?paginated=true&page=${targetPage}&page_size=20`)
      .then((res) => {
        setLogs(res.items);
        setPage(res.page);
        setTotalPages(res.total_pages);
        setTotalRecords(res.total_records);
      })
      .catch(() => setLogs([]));
  };

  useEffect(() => {
    loadLogs(1);
  }, [isPreviewMode]);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl font-extrabold text-eco-dark">Immutable Audit Logs</h1>
      <Card>
        <DataTable
          data={logs}
          rowKey={(l) => l.id}
          columns={[
            { key: 'action', header: 'Action', render: (l) => <span className="font-mono text-xs font-bold text-eco-primary">{l.action}</span> },
            { key: 'role', header: 'Actor Role', render: (l) => l.actor_role || 'system' },
            { key: 'entity', header: 'Entity', render: (l) => l.entity_type },
            { key: 'time', header: 'Timestamp', render: (l) => formatDateTime(l.created_at) },
          ]}
        />
        <Pagination page={page} totalPages={totalPages} totalRecords={totalRecords} onPageChange={(next) => loadLogs(next)} />
      </Card>
    </div>
  );
}
