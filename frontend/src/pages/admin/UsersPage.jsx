import { useState, useEffect, useCallback } from 'react'
import { Table, Button, Tag, Space, message, Popconfirm, Modal, Select, Typography } from 'antd'
import { CheckOutlined, CloseOutlined, DeleteOutlined, EditOutlined } from '@ant-design/icons'
import api from '../../api/axios'

const { Text } = Typography

export default function UsersPage({ onPendingChange }) {
  const [users, setUsers]     = useState([])
  const [clients, setClients] = useState([])
  const [loading, setLoading] = useState(false)

  // Модальное окно назначения юрлица (используется и при активации, и при смене)
  const [modal, setModal] = useState({ open: false, user: null, clientId: null, activating: false })

  const fetchUsers = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/api/auth/users')
      setUsers(res.data)
      onPendingChange?.(res.data.filter(u => !u.is_active).length)
    } catch {
      message.error('Ошибка загрузки пользователей')
    } finally {
      setLoading(false)
    }
  }, [onPendingChange])

  const fetchClients = useCallback(async () => {
    try {
      const res = await api.get('/api/clients')
      setClients(res.data)
    } catch {
      // не критично
    }
  }, [])

  useEffect(() => {
    fetchUsers()
    fetchClients()
  }, [fetchUsers, fetchClients])

  const clientName = (clientId) => {
    if (!clientId) return '—'
    const found = clients.find(c => c.id === clientId)
    return found ? (found.short_name || found.name) : `ID:${clientId}`
  }

  // Открыть модальное окно для активации нового пользователя
  const openActivateModal = (user) => {
    setModal({ open: true, user, clientId: user.client_id || null, activating: true })
  }

  // Открыть модальное окно для смены юрлица у активного пользователя
  const openChangeClientModal = (user) => {
    setModal({ open: true, user, clientId: user.client_id || null, activating: false })
  }

  const handleModalConfirm = async () => {
    const { user, clientId, activating } = modal
    try {
      await api.put(`/api/auth/users/${user.id}/activate`, {
        is_active: true,
        client_id: clientId,
      })
      message.success(activating ? 'Пользователь активирован' : 'Юрлицо обновлено')
      setModal({ open: false, user: null, clientId: null, activating: false })
      fetchUsers()
    } catch {
      message.error('Ошибка обновления')
    }
  }

  const handleDeactivate = async (userId) => {
    try {
      await api.put(`/api/auth/users/${userId}/activate`, { is_active: false })
      message.success('Пользователь деактивирован')
      fetchUsers()
    } catch {
      message.error('Ошибка деактивации')
    }
  }

  const handleDelete = async (userId) => {
    try {
      await api.delete(`/api/auth/users/${userId}`)
      message.success('Пользователь удалён')
      fetchUsers()
    } catch (err) {
      message.error(err.response?.data?.detail || 'Ошибка удаления')
    }
  }

  const columns = [
    {
      title: 'ID',
      dataIndex: 'id',
      width: 55,
    },
    {
      title: 'Логин',
      dataIndex: 'username',
      width: 140,
    },
    {
      title: 'Email',
      dataIndex: 'email',
      width: 200,
    },
    {
      title: 'Контакт',
      dataIndex: 'full_name',
      width: 160,
      render: v => v || '—',
    },
    {
      title: 'Компания',
      dataIndex: 'company_name',
      width: 180,
      render: v => v || '—',
    },
    {
      title: 'Телефон',
      dataIndex: 'phone',
      width: 140,
      render: v => v || '—',
    },
    {
      title: 'Юрлицо',
      dataIndex: 'client_id',
      width: 180,
      render: (clientId, record) => {
        if (record.role === 'admin') return <Tag color="blue">Администратор</Tag>
        const name = clientName(clientId)
        return (
          <Space size={4}>
            <span>{name}</span>
            {record.is_active && (
              <Button
                type="link"
                size="small"
                icon={<EditOutlined />}
                style={{ padding: 0 }}
                onClick={() => openChangeClientModal(record)}
              />
            )}
          </Space>
        )
      },
    },
    {
      title: 'Статус',
      dataIndex: 'is_active',
      width: 110,
      render: v => (
        <Tag color={v ? 'green' : 'orange'}>
          {v ? 'Активен' : 'Ожидает'}
        </Tag>
      ),
    },
    {
      title: 'Действия',
      width: 220,
      render: (_, record) => {
        if (record.role === 'admin') return null

        if (!record.is_active) {
          // Новая заявка — Принять (с выбором юрлица) + Отклонить
          return (
            <Space>
              <Button
                size="small"
                type="primary"
                icon={<CheckOutlined />}
                onClick={() => openActivateModal(record)}
              >
                Принять
              </Button>
              <Popconfirm
                title="Отклонить и удалить заявку?"
                description="Пользователь будет удалён из системы"
                onConfirm={() => handleDelete(record.id)}
                okText="Удалить"
                okButtonProps={{ danger: true }}
                cancelText="Отмена"
              >
                <Button size="small" danger icon={<CloseOutlined />}>
                  Отклонить
                </Button>
              </Popconfirm>
            </Space>
          )
        }

        // Активный пользователь — Деактивировать + Удалить
        return (
          <Space>
            <Popconfirm
              title={`Деактивировать «${record.username}»?`}
              description="Пользователь не сможет войти в систему"
              onConfirm={() => handleDeactivate(record.id)}
              okText="Деактивировать"
              cancelText="Отмена"
            >
              <Button size="small" icon={<CloseOutlined />}>
                Деактив.
              </Button>
            </Popconfirm>
            <Popconfirm
              title={`Удалить «${record.username}»?`}
              description="Это действие нельзя отменить"
              onConfirm={() => handleDelete(record.id)}
              okText="Удалить"
              okButtonProps={{ danger: true }}
              cancelText="Отмена"
            >
              <Button size="small" danger icon={<DeleteOutlined />}>
                Удалить
              </Button>
            </Popconfirm>
          </Space>
        )
      },
    },
  ]

  const pending = users.filter(u => !u.is_active).length

  return (
    <div>
      {pending > 0 && (
        <div style={{
          background: '#fffbe6', border: '1px solid #ffe58f',
          borderRadius: 8, padding: '12px 16px', marginBottom: 16, color: '#d48806',
        }}>
          ⚠️ Ожидают подтверждения: <strong>{pending}</strong> заявок
        </div>
      )}

      <Table
        dataSource={users}
        columns={columns}
        rowKey="id"
        loading={loading}
        size="small"
        scroll={{ x: 1200 }}
        pagination={{
          pageSize: 20,
          showTotal: total => `Всего: ${total} пользователей`,
        }}
      />

      {/* Модальное окно: выбор юрлица при активации или смене */}
      <Modal
        title={modal.activating ? 'Активировать пользователя' : 'Изменить юрлицо'}
        open={modal.open}
        onOk={handleModalConfirm}
        onCancel={() => setModal({ open: false, user: null, clientId: null, activating: false })}
        okText={modal.activating ? 'Активировать' : 'Сохранить'}
        cancelText="Отмена"
      >
        {modal.user && (
          <>
            <p>
              Пользователь: <strong>{modal.user.username}</strong>
              {modal.user.company_name && (
                <Text type="secondary"> ({modal.user.company_name})</Text>
              )}
            </p>
            <div style={{ marginBottom: 8 }}>
              Выберите юрлицо (организацию-клиента):
            </div>
            <Select
              value={modal.clientId}
              onChange={v => setModal(prev => ({ ...prev, clientId: v }))}
              placeholder="Выберите юрлицо..."
              allowClear
              style={{ width: '100%' }}
              options={clients.map(c => ({
                value: c.id,
                label: c.short_name ? `${c.name} (${c.short_name})` : c.name,
              }))}
            />
            {clients.length === 0 && (
              <div style={{ marginTop: 8, color: '#999', fontSize: 12 }}>
                Список юрлиц пуст. Добавьте клиентов в разделе «Справочники».
              </div>
            )}
          </>
        )}
      </Modal>
    </div>
  )
}
