import { useState, useEffect } from 'react'
import { Layout, Menu, Typography, Button, Input, Modal, Spin, Tag, Divider, Badge } from 'antd'
import {
  TableOutlined,
  LogoutOutlined,
  UserOutlined,
  FileTextOutlined,
  AuditOutlined,
  DatabaseOutlined,
  SearchOutlined,
} from '@ant-design/icons'
import { useAuth } from '../../context/AuthContext'
import { useNavigate } from 'react-router-dom'
import ShipmentsTable from '../../components/OrdersTable'
import InvoicesTable from '../../components/InvoicesTable'
import UsersPage from './UsersPage'
import WorkTable from '../../components/WorkTable'
import ReferencesPage from './ReferencesPage'
import api from '../../api/axios'

const { Sider, Content, Header } = Layout
const { Title } = Typography

const TITLES = {
  work:      'Рабочая таблица (перевозки)',
  shipments: 'Реестр перевозок',
  invoices:  'Счета-фактуры',
  users:     'Пользователи',
  refs:      'Справочники',
}

export default function AdminDashboard() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [activeMenu, setActiveMenu] = useState('work')
  const [pendingUsers, setPendingUsers] = useState(0)

  useEffect(() => {
    api.get('/api/auth/users').then(res => {
      const pending = res.data.filter(u => !u.is_active).length
      setPendingUsers(pending)
    }).catch(() => {})
  }, [])

  const [trackInput, setTrackInput]   = useState('')
  const [trackOpen, setTrackOpen]     = useState(false)
  const [trackResults, setTrackResults] = useState([])

  const parseContainers = (input) =>
    input.split(/[\s,;|/\\]+/).map(s => s.trim().toUpperCase()).filter(Boolean)

  const handleTrackSearch = async () => {
    const containers = parseContainers(trackInput)
    if (!containers.length) return
    const initial = containers.map(c => ({ container: c, loading: true, result: null, error: null }))
    setTrackResults(initial)
    setTrackOpen(true)
    await Promise.all(containers.map(async (container, idx) => {
      try {
        const res = await api.post('/api/track', { container_number: container })
        setTrackResults(prev => prev.map((r, i) =>
          i === idx ? { ...r, loading: false, result: res.data } : r
        ))
      } catch (err) {
        const msg = err.response?.data?.detail || 'Ошибка запроса'
        setTrackResults(prev => prev.map((r, i) =>
          i === idx ? { ...r, loading: false, error: msg } : r
        ))
      }
    }))
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <>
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
            {
              key: 'work',
              icon: <FileTextOutlined />,
              label: 'Рабочая таблица',
            },
            {
              key: 'shipments',
              icon: <TableOutlined />,
              label: 'Реестр перевозок',
            },
            {
              key: 'invoices',
              icon: <AuditOutlined />,
              label: 'Счета-фактуры',
            },
            {
              key: 'refs',
              icon: <DatabaseOutlined />,
              label: 'Справочники',
            },
            {
              key: 'users',
              icon: <UserOutlined />,
              label: (
                <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  Пользователи
                  {pendingUsers > 0 && <Badge count={pendingUsers} />}
                </span>
              ),
            },
          ]}
        />

        {/* Быстрый трекинг в боковой панели */}
        <div style={{ padding: '12px 12px 0', marginTop: 8 }}>
          <Divider style={{ borderColor: '#ffffff22', margin: '0 0 10px' }} />
          <div style={{
            color: '#ffffff88', fontSize: 11, marginBottom: 6,
            textTransform: 'uppercase', letterSpacing: 1,
          }}>
            Трекинг контейнеров
          </div>
          <Input.TextArea
            value={trackInput}
            onChange={e => setTrackInput(e.target.value)}
            placeholder={'HNKU1234567\nESFU9876543'}
            autoSize={{ minRows: 2, maxRows: 5 }}
            style={{ fontSize: 12, marginBottom: 8 }}
            onKeyDown={e => { if (e.key === 'Enter' && e.ctrlKey) handleTrackSearch() }}
          />
          <Button
            block
            icon={<SearchOutlined />}
            onClick={handleTrackSearch}
            disabled={!trackInput.trim()}
            style={{ marginBottom: 8 }}
          >
            Найти дислокацию
          </Button>
        </div>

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
            {TITLES[activeMenu] || ''}
          </Title>
        </Header>

        <Content style={{ margin: '16px', overflow: 'auto' }}>
          {activeMenu === 'work'      && <WorkTable />}
          {activeMenu === 'shipments' && <ShipmentsTable />}
          {activeMenu === 'invoices'  && <InvoicesTable />}
          {activeMenu === 'refs'      && <ReferencesPage />}
          {activeMenu === 'users'     && <UsersPage onPendingChange={setPendingUsers} />}
        </Content>
      </Layout>
    </Layout>

    {/* Модальное окно результатов трекинга */}
    <Modal
      title="Дислокация контейнеров"
      open={trackOpen}
      onCancel={() => setTrackOpen(false)}
      footer={null}
      width={600}
      maskClosable={false}
    >
      {trackResults.map(({ container, loading, result, error }) => (
        <div
          key={container}
          style={{
            marginBottom: 16, padding: '12px 16px',
            background: '#fafafa', border: '1px solid #f0f0f0', borderRadius: 8,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
            <Tag color="blue" style={{ fontFamily: 'monospace', fontSize: 13 }}>
              {container}
            </Tag>
            {loading && <Spin size="small" />}
            {!loading && result && <Tag color="green">Найден</Tag>}
            {!loading && error  && <Tag color="red">Не найден</Tag>}
          </div>
          {loading && <div style={{ color: '#999', fontSize: 13 }}>Запрос к Евросиб...</div>}
          {!loading && result && (
            <div style={{ fontSize: 13, lineHeight: 1.8 }}>
              {result.location.split(' | ').map((line, i) => (
                <div key={i} style={{ color: '#333' }}>{line}</div>
              ))}
            </div>
          )}
          {!loading && error && <div style={{ color: '#ff4d4f', fontSize: 13 }}>{error}</div>}
        </div>
      ))}
    </Modal>
    </>
  )
}
