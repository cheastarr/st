import { Form, Input, Button, Card, Typography, message } from 'antd'
import { useNavigate } from 'react-router-dom'
import api from '../../api/axios'

const { Title, Paragraph } = Typography

export default function RegisterPage() {
  const navigate = useNavigate()
  const [form] = Form.useForm()

  const onFinish = async (values) => {
    try {
      await api.post('/api/auth/register', values)
      message.success('Заявка отправлена! Ожидайте подтверждения администратора.')
      navigate('/')
    } catch (err) {
      const detail = err.response?.data?.detail
      if (Array.isArray(detail)) {
        message.error(detail[0]?.msg || 'Ошибка отправки заявки')
      } else {
        message.error(typeof detail === 'string' ? detail : 'Ошибка отправки заявки')
      }
    }
  }

  return (
    <div style={{
      display: 'flex',
      justifyContent: 'center',
      alignItems: 'center',
      minHeight: '100vh',
      background: '#f0f2f5',
    }}>
      <Card style={{ width: 480 }}>
        <Title level={3} style={{ textAlign: 'center', marginBottom: 8 }}>
          Подать заявку
        </Title>
        <Paragraph style={{ textAlign: 'center', color: '#666', marginBottom: 24 }}>
          После отправки администратор рассмотрит вашу заявку и создаст аккаунт
        </Paragraph>

        <Form form={form} layout="vertical" onFinish={onFinish}>
          <Form.Item
            label="Логин"
            name="username"
            rules={[{ required: true, message: 'Введите логин' }]}
          >
            <Input size="large" placeholder="Придумайте логин" />
          </Form.Item>

          <Form.Item
            label="Email"
            name="email"
            rules={[
              { required: true, message: 'Введите email' },
              { type: 'email', message: 'Некорректный email' }
            ]}
          >
            <Input size="large" placeholder="example@mail.ru" />
          </Form.Item>

          <Form.Item
            label="Пароль"
            name="password"
            rules={[
              { required: true, message: 'Введите пароль' },
              { min: 6, message: 'Минимум 6 символов' }
            ]}
          >
            <Input.Password size="large" placeholder="Придумайте пароль" />
          </Form.Item>

          <Form.Item
            label="Контактное лицо"
            name="full_name"
          >
            <Input size="large" placeholder="Иванов Иван Иванович" />
          </Form.Item>

          <Form.Item
            label="Название компании"
            name="company_name"
          >
            <Input size="large" placeholder="ООО Ваша компания" />
          </Form.Item>

          <Form.Item
            label="Телефон"
            name="phone"
          >
            <Input size="large" placeholder="+7 (999) 999-99-99" />
          </Form.Item>

          <Form.Item>
            <Button type="primary" htmlType="submit" block size="large">
              Отправить заявку
            </Button>
          </Form.Item>

          <div style={{ textAlign: 'center' }}>
            <Button type="link" onClick={() => navigate('/login')}>
              Уже есть аккаунт? Войти
            </Button>
            <Button type="link" onClick={() => navigate('/')}>
              На главную
            </Button>
          </div>
        </Form>
      </Card>
    </div>
  )
}