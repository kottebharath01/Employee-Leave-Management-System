import apiClient from './axios';

export async function getLeaveRequests({ status, page, pageSize } = {}) {
  const params = {};
  if (status) {
    params.status = status;
  }
  if (page) {
    params.page = page;
  }
  if (pageSize) {
    params.page_size = pageSize;
  }
  const { data } = await apiClient.get('/leaves/requests/', { params });
  return data;
}

export async function getLeaveRequestDetail(requestId) {
  const { data } = await apiClient.get(`/leaves/requests/${requestId}/`);
  return data;
}

export async function cancelLeaveRequest(requestId, comment = '') {
  const { data } = await apiClient.post(
    `/leaves/requests/${requestId}/cancel/`,
    {
      comment,
    }
  );
  return data;
}

export async function getLeaveBalances(year) {
  const { data } = await apiClient.get('/leaves/balances/', {
    params: { year },
  });
  return data;
}

export async function getLeaveTypes() {
  const { data } = await apiClient.get('/leaves/types/');
  return data;
}

export async function previewLeaveRequest(payload) {
  const { data } = await apiClient.post('/leaves/requests/preview/', payload);
  return data;
}

export async function createLeaveRequest(payload) {
  const { data } = await apiClient.post('/leaves/requests/', payload);
  return data;
}

export async function getPendingApprovals({ page, pageSize } = {}) {
  const params = {};
  if (page) {
    params.page = page;
  }
  if (pageSize) {
    params.page_size = pageSize;
  }
  const { data } = await apiClient.get('/approvals/pending/', { params });
  return data;
}

export async function approveLeaveRequest(requestId, comment = '') {
  const { data } = await apiClient.post(`/approvals/${requestId}/approve/`, {
    comment,
  });
  return data;
}

export async function rejectLeaveRequest(requestId, comment) {
  const { data } = await apiClient.post(`/approvals/${requestId}/reject/`, {
    comment,
  });
  return data;
}
