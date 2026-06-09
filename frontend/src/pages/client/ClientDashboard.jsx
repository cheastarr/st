import { useState, useEffect, useCallback } from 'react'
import {
  Layout, Menu, Typography, Button, Table, Tag, Space,
  message, Form, Input, Descriptions, Tooltip
} from 'antd'
import {
  TableOutlined, LogoutOutlined, UserOutlined, EnvironmentOutlined
} from '@ant-design/icons'
import { useAuth } from '../../context/AuthContext'
import { useNavigate } from 'react-router-dom'
import api from '../../api/axios'

const { Sider, Header, Content } = Layout
const { Title, Text } = Typography

export default function ClientDashboard() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const [shipments, setShipments]         = useState([])
  const [loading, setLoading]             = useState(false)
  const [trackingLoading, setTrackingLoading] = useState({})
  const [activeMenu, setActiveMenu]       = useState('shipments')
  const [profile, setProfile]             = useState(null)
  const [clientName, setClientName]       = useState(null)
  const [pwdLoading, setPwdLoading]       = useState(false)
  const [form] = Form.useForm()

  // Справочники для расшифровки ID
  const [refs, setRefs] = useState({ routes: [], carriers: [] })

  const loadRefs = useCallback(async () => {
    try {
      const [ro, ca] = await Promise.all([
        api.get('/api/routes'),
        api.get('/api/carriers'),
      ])
      setRefs({ routes: ro.data, carriers: ca.data })
    } catch { /* не критично */ }
  }, [])

  const fetchShipments = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/api/shipments')
      setShipments(res.data)
    } catch {
      message.error('Ошибка загрузки перевозок')
    } finally {
      setLoading(false)
    }
  }, [])

  const fetchProfile = useCallback(async () => {
    try {
      const res = await api.get('/api/auth/me')
      setProfile(res.data)
      // Если у пользователя привязана организация — подтягиваем её название
      if (res.data.client_id) {
        try {
          const clients = await api.get('/api/clients')
          const found = clients.data.find(c => c.id === res.data.client_id)
          setClientName(found ? (found.short_name || found.name) : null)
        } catch { /* не критично */ }
      }
    } catch {
      setProfile(user)
    }
  }, [user])

  useEffect(() => {
    loadRefs()
    fetchShipments()
  }, [loadRefs, fetchShipments])

  useEffect(() => {
    if (activeMenu === 'profile') fetchProfile()
  }, [activeMenu, fetchProfile])

  const findName = (arr, id, labelFn) => {
    if (!id) return '—'
    const found = arr.find(x => x.id === id)
    return found ? labelFn(found) : '—'
  }

  const handleTrack = async (shipment) => {
    if (!shipment.container_number) {
      message.warning('Нет номера контейнера')
      return
    }
    setTrackingLoading(prev => ({ ...prev, [shipment.id]: true }))
    try {
      const res = await api.post('/api/track', {
        container_number: shipment.container_number,
        shipment_id: shipment.id,
      })
      message.success(`Дислокация обновлена: ${res.data.location}`)
      fetchShipments()
    } catch (e) {
      message.error(e.response?.data?.detail || 'Не удалось получить дислокацию')
    } finally {
      setTrackingLoading(prev => ({ ...prev, [shipment.id]: false }))
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const handleChangePassword = async (values) => {
    if (values.new_password !== values.confirm_password) {
      message.error('Новый пароль и подтверждение не совпадают')
      return
    }
    setPwdLoading(true)
    try {
      await api.put('/api/auth/me/password', {
        old_password: values.old_password,
        new_password: values.new_password,
      })
      message.success('Пароль успешно изменён')
      form.resetFields()
    } catch (err) {
      message.error(err.response?.data?.detail || 'Ошибка смены пароля')
    } finally {
      setPwdLoading(false)
    }
  }

  const columns = [
    {
      title: 'Контейнер',
      dataIndex: 'container_number',
      width: 130,
      render: v => v ? <code>{v}</code> : '—',
    },
    {
      title: 'Тип',
      dataIndex: 'container_type',
      width: 75,
      render: v => v || '—',
    },
    {
      title: 'Маршрут',
      dataIndex: 'route_id',
      width: 200,
      render: id => findName(refs.routes, id, r => `${r.city_from} — ${r.city_to}`),
    },
    {
      title: 'Перевозчик',
      dataIndex: 'carrier_id',
      width: 140,
      render: id => findName(refs.carriers, id, c => c.name),
    },
    {
      title: 'Дата отправки',
      dataIndex: 'departure_date',
      width: 120,
      render: v => v?.slice(0, 10) || '—',
      sorter: (a, b) => new Date(a.departure_date) - new Date(b.departure_date),
    },
    {
      title: 'План. прибытие',
      dataIndex: 'planned_arrival_date',
      width: 125,
      render: v => v?.slice(0, 10) || '—',
    },
    {
      title: 'Факт. прибытие',
      dataIndex: 'actual_arrival_date',
      width: 125,
      render: v => v?.slice(0, 10) || '—',
    },
    {
      title: 'Разгрузка',
      dataIndex: 'unloading_date',
      width: 110,
      render: v => v?.slice(0, 10) || '—',
    },
    {
      title: 'Дней хранения',
      dataIndex: 'storage_days',
      width: 115,
      render: v => v ?? '—',
    },
    {
      title: 'Бесплатно до',
      dataIndex: 'free_storage_until',
      width: 120,
      render: v => {
        if (!v) return '—'
        const date = new Date(v)
        const today = new Date()
        const isExpired = date < today
        return (
          <Tag color={isExpired ? 'red' : 'green'}>
            {v.slice(0, 10)}
          </Tag>
        )
      },
    },
    {
      title: 'Ставка',
      dataIndex: 'client_rate',
      width: 120,
      render: v => v ? `${Number(v).toLocaleString()} ₽` : '—',
      sorter: (a, b) => (Number(a.client_rate) || 0) - (Number(b.client_rate) || 0),
    },
    {
      title: '№ счёта',
      dataIndex: 'invoice_number_dt',
      width: 120,
      render: v => v ? <Tag color="blue">{v}</Tag> : '—',
    },
    {
      title: 'Местоположение',
      dataIndex: 'last_location',
      width: 220,
      render: (v, record) => (
        <Space direction="vertical" size={2}>
          <Space size={4}>
            <span style={{ fontSize: 12 }}>{v || '—'}</span>
            <Tooltip title="Обновить дислокацию">
              <Button
                type="link"
                size="small"
                icon={<EnvironmentOutlined />}
                loading={!!trackingLoading[record.id]}
                onClick={() => handleTrack(record)}
                disabled={!record.container_number}
                style={{ padding: 0 }}
              />
            </Tooltip>
          </Space>
          {record.last_parsed_at && (
            <Text type="secondary" style={{ fontSize: 10 }}>
              {new Date(record.last_parsed_at).toLocaleString('ru')}
            </Text>
          )}
        </Space>
      ),
    },
  ]

  const profileData = profile || user

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={220} style={{ background: '#001529' }}>
        <div style={{
          color: 'white', textAlign: 'center',
          padding: '20px 10px', fontSize: 16, fontWeight: 'bold',
          borderBottom: '1px solid #ffffff22',
        }}>
          СТ Экспедирование
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[activeMenu]}
          onClick={({ key }) => setActiveMenu(key)}
          items={[
            { key: 'shipments', icon: <TableOutlined />, label: 'Мои перевозки' },
            { key: 'profile',   icon: <UserOutlined />,  label: 'Профиль' },
          ]}
        />
        <div style={{
          position: 'absolute', bottom: 0, width: '100%',
          padding: '16px', borderTop: '1px solid #ffffff22',
        }}>
          <div style={{ color: '#ffffff88', fontSize: 12, marginBottom: 8 }}>
            <UserOutlined /> {user?.username}
          </div>
          <Button block danger icon={<LogoutOutlined />} onClick={handleLogout}>
            Выйти
          </Button>
        </div>
      </Sider>

      <Layout>
        <Header style={{
          background: '#fff', padding: '0 24px',
          display: 'flex', alignItems: 'center',
          borderBottom: '1px solid #f0f0f0',
        }}>
          <Title level={4} style={{ margin: 0 }}>
            {activeMenu === 'shipments' ? 'Мои перевозки' : 'Профиль'}
          </Title>
        </Header>

        <Content style={{ margin: 16 }}>
          {activeMenu === 'shipments' && (
            <Table
              dataSource={shipments}
              columns={columns}
              rowKey="id"
              loading={loading}
              size="small"
              scroll={{ x: 1600 }}
              pagination={{
                pageSize: 20,
                showTotal: total => `Всего: ${total} перевозок`,
              }}
            />
          )}

          {activeMenu === 'profile' && (
            <div style={{ maxWidth: 560 }}>
              <div style={{ background: 'white', padding: 24, borderRadius: 8, marginBottom: 24 }}>
                <Title level={4} style={{ marginTop: 0 }}>Данные профиля</Title>
                <Descriptions column={1} bordered size="small">
                  <Descriptions.Item label="Логин">
                    {profileData?.username}
                  </Descriptions.Item>
                  <Descriptions.Item label="Email">
                    {profileData?.email || '—'}
                  </Descriptions.Item>
                  <Descriptions.Item label="Организация">
                    {clientName || '—'}
                  </Descriptions.Item>
                  <Descriptions.Item label="Контактное лицо">
                    {profileData?.full_name || '—'}
                  </Descriptions.Item>
                  <Descriptions.Item label="Компания">
                    {profileData?.company_name || '—'}
                  </Descriptions.Item>
                  <Descriptions.Item label="Телефон">
                    {profileData?.phone || '—'}
                  </Descriptions.Item>
                  <Descriptions.Item label="Дата регистрации">
                    {profileData?.created_at
                      ? new Date(profileData.created_at).toLocaleDateString('ru')
                      : '—'}
                  </Descriptions.Item>
                </Descriptions>
                <div style={{ marginTop: 16, color: '#888', fontSize: 13 }}>
                  Для изменения данных свяжитесь с администратором
                </div>
              </div>

              <div style={{ background: 'white', padding: 24, borderRadius: 8 }}>
                <Title level={4} style={{ marginTop: 0 }}>Смена пароля</Title>
                <Form
                  form={form}
                  layout="vertical"
                  onFinish={handleChangePassword}
                  style={{ maxWidth: 400 }}
                >
                  <Form.Item
                    label="Текущий пароль"
                    name="old_password"
                    rules={[{ required: true, message: 'Введите текущий пароль' }]}
                  >
                    <Input.Password />
                  </Form.Item>
                  <Form.Item
                    label="Новый пароль"
                    name="new_password"
                    rules={[
                      { required: true, message: 'Введите новый пароль' },
                      { min: 6, message: 'Минимум 6 символов' },
                    ]}
                  >
                    <Input.Password />
                  </Form.Item>
                  <Form.Item
                    label="Подтверждение нового пароля"
                    name="confirm_password"
                    rules={[{ required: true, message: 'Подтвердите новый пароль' }]}
                  >
                    <Input.Password />
                  </Form.Item>
                  <Form.Item>
                    <Button type="primary" htmlType="submit" loading={pwdLoading}>
                      Изменить пароль
                    </Button>
                  </Form.Item>
                </Form>
              </div>
            </div>
          )}
        </Content>
      </Layout>
    </Layout>
  )
}
