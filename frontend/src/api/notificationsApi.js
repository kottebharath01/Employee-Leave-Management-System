import apiClient from './axios';

export async function getNotifications({ page = 1, pageSize } = {}) {
  const params = { page };
  if (pageSize) {
    params.page_size = pageSize;
  }
  const { data } = await apiClient.get('/notifications/', { params });
  return data;
}

export async function getUnreadNotificationCount() {
  const { data } = await apiClient.get('/notifications/unread-count/');
  return data;
}

export async function markNotificationRead(notificationId) {
  const { data } = await apiClient.post(
    `/notifications/${notificationId}/read/`
  );
  return data;
}

export async function markAllNotificationsRead() {
  const { data } = await apiClient.post('/notifications/mark-all-read/');
  return data;
}
