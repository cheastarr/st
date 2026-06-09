import { Button, Typography, Space } from 'antd'
import {
  EnvironmentOutlined,
  CalculatorOutlined,
  UserOutlined,
  MailOutlined,
  CompassOutlined,
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'

const { Title, Paragraph, Text } = Typography

const SERVICES = [
  {
    icon: <CompassOutlined style={{ fontSize: 40, color: '#1677ff' }} />,
    title: 'Трекинг контейнеров',
    desc: 'Отслеживание местоположения груза в реальном времени — без звонков менеджеру.',
  },
  {
    icon: <CalculatorOutlined style={{ fontSize: 40, color: '#1677ff' }} />,
    title: 'Расчёт стоимости',
    desc: 'Автоматический расчёт тарифов с учётом сверхнормативного хранения и доп. сборов.',
  },
  {
    icon: <UserOutlined style={{ fontSize: 40, color: '#1677ff' }} />,
    title: 'Личный кабинет',
    desc: 'Все ваши заказы, статусы оплат и история перевозок в одном месте.',
  },
]

export default function GuestHome() {
  const navigate = useNavigate()

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', background: '#fff' }}>

      {/* ── Шапка ── */}
      <header style={{
        background: '#001529',
        padding: '0 48px',
        height: 64,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        position: 'sticky',
        top: 0,
        zIndex: 100,
        boxShadow: '0 2px 8px rgba(0,0,0,.4)',
      }}>
        <div style={{ color: '#fff', fontSize: 18, fontWeight: 700, letterSpacing: 0.5 }}>
          СТ Экспедирование
        </div>
        <Space>
          <Button ghost onClick={() => navigate('/register')}>
            Подать заявку
          </Button>
          <Button type="primary" onClick={() => navigate('/login')}>
            Войти
          </Button>
        </Space>
      </header>

      {/* ── Герой ── */}
      <section style={{
        background: 'linear-gradient(135deg, #001529 0%, #00336e 100%)',
        padding: '100px 48px 90px',
        textAlign: 'center',
        flex: 'none',
      }}>
        <Title style={{ color: '#fff', fontSize: 46, fontWeight: 700, marginBottom: 20 }}>
          Логистика и экспедирование грузов
        </Title>
        <Paragraph style={{ color: '#ffffffbb', fontSize: 18, maxWidth: 580, margin: '0 auto 40px' }}>
          Контейнерные и автоперевозки по России. Мониторинг грузов,
          управление заказами и прозрачная отчётность для каждого клиента.
        </Paragraph>
        <Space size={16}>
          <Button
            type="primary"
            size="large"
            onClick={() => navigate('/login')}
            style={{ height: 46, paddingInline: 32, fontSize: 15 }}
          >
            Войти в личный кабинет
          </Button>
          <Button
            size="large"
            ghost
            onClick={() => navigate('/register')}
            style={{ height: 46, paddingInline: 32, fontSize: 15 }}
          >
            Стать клиентом
          </Button>
        </Space>
      </section>

      {/* ── Услуги ── */}
      <section style={{ background: '#f7f9fc', padding: '72px 48px', flex: 1 }}>
        <Title level={2} style={{ textAlign: 'center', marginBottom: 48, color: '#001529' }}>
          Что мы предлагаем
        </Title>
        <div style={{
          display: 'flex',
          justifyContent: 'center',
          gap: 32,
          flexWrap: 'wrap',
          maxWidth: 1000,
          margin: '0 auto',
        }}>
          {SERVICES.map(s => (
            <div key={s.title} style={{
              background: '#fff',
              borderRadius: 12,
              padding: '36px 32px',
              width: 280,
              textAlign: 'center',
              boxShadow: '0 2px 16px rgba(0,0,0,.07)',
              border: '1px solid #e8edf2',
            }}>
              <div style={{ marginBottom: 20 }}>{s.icon}</div>
              <Title level={4} style={{ marginBottom: 12, color: '#001529' }}>{s.title}</Title>
              <Paragraph style={{ color: '#666', margin: 0 }}>{s.desc}</Paragraph>
            </div>
          ))}
        </div>
      </section>

      {/* ── Контакты ── */}
      <section style={{
        background: '#001529',
        padding: '56px 48px',
        textAlign: 'center',
      }}>
        <Title level={3} style={{ color: '#fff', marginBottom: 32 }}>
          Контакты
        </Title>
        <div style={{ display: 'flex', justifyContent: 'center', gap: 48, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <MailOutlined style={{ color: '#1677ff', fontSize: 20 }} />
            <Text style={{ color: '#ffffffcc', fontSize: 16 }}>example@mail.ru</Text>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <EnvironmentOutlined style={{ color: '#1677ff', fontSize: 20 }} />
            <Text style={{ color: '#ffffffcc', fontSize: 16 }}>City</Text>
          </div>
        </div>
      </section>

      {/* ── Подвал ── */}
      <footer style={{
        background: '#000c17',
        color: '#ffffff55',
        textAlign: 'center',
        padding: '20px',
        fontSize: 13,
      }}>
        © 2026 ООО СТ Экспедирование. Все права защищены.
      </footer>

    </div>
  )
}
