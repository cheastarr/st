import { Form, Input, Button, Card, Typography, message } from 'antd'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import api from '../api/axios'

const { Title } = Typography

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const onFinish = async (values) => {
    try {
      const formData = new FormData()
      formData.append('username', values.username)
      formData.append('password', values.password)

      const res = await api.post('/api/auth/login', formData)
      const token = res.data.access_token

      // Получаем данные о пользователе
      const userRes = await api.get('/api/auth/me', {
        headers: { Authorization: `Bearer ${token}` }
      })

      login(userRes.data, token)

      if (userRes.data.role === 'admin') {
        navigate('/admin')
      } else {
        navigate('/client')
      }
    } catch (err) {
      message.error('Неверный логин или пароль')
    }
  }

  return (
    <div style={{
      display: 'flex',
      justifyContent: 'center',
      alignItems: 'center',
      minHeight: '100vh',
      background: '#f0f2f5'
    }}>
      <Card style={{ width: 380 }}>
        <Title level={3} style={{ textAlign: 'center', marginBottom: 24 }}>
          СТ Экспедирование
        </Title>
        <Form layout="vertical" onFinish={onFinish}>
          <Form.Item
            label="Логин"
            name="username"
            rules={[{ required: true, message: 'Введите логин' }]}
          >
            <Input size="large" placeholder="Логин" />
          </Form.Item>
          <Form.Item
            label="Пароль"
            name="password"
            rules={[{ required: true, message: 'Введите пароль' }]}
          >
            <Input.Password size="large" placeholder="Пароль" />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit" block size="large">
              Войти
            </Button>
          </Form.Item>
        </Form>
        <div style={{ textAlign: 'center', marginTop: 12 }}>
          <Button type="link" onClick={() => navigate('/')}>
            На главную
          </Button>
        </div>
      </Card>
    </div>
  )
}