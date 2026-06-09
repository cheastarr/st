import { useState, useEffect, useCallback } from 'react'
import {
  Tabs, Table, Button, Space, Modal, Form, Input,
  InputNumber, Select, Popconfirm, message, Tag
} from 'antd'
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons'
import api from '../../api/axios'

// ─── Универсальная CRUD-таблица справочника ───────────────────────────────────
function RefTable({ url, tableColumns, formFields, entityLabel, createInitialValues = {} }) {
  const [data, setData]       = useState([])
  const [loading, setLoading] = useState(false)
  const [modal, setModal]     = useState({ open: false, record: null })
  const [saving, setSaving]   = useState(false)
  const [form] = Form.useForm()

  const fetchData = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get(url)
      setData(res.data)
    } catch {
      message.error(`Ошибка загрузки: ${entityLabel}`)
    } finally {
      setLoading(false)
    }
  }, [url, entityLabel])

  useEffect(() => { fetchData() }, [fetchData])

  const openCreate = () => {
    form.resetFields()
    form.setFieldsValue(createInitialValues)
    setModal({ open: true, record: null })
  }

  const openEdit = (record) => {
    form.resetFields()
    form.setFieldsValue(record)
    setModal({ open: true, record })
  }

  const handleSave = async () => {
    let values
    try { values = await form.validateFields() } catch { return }
    setSaving(true)
    try {
      if (modal.record) {
        await api.put(`${url}/${modal.record.id}`, values)
        message.success('Сохранено')
      } else {
        await api.post(url, values)
        message.success('Добавлено')
      }
      setModal({ open: false, record: null })
      fetchData()
    } catch (e) {
      message.error(e.response?.data?.detail || 'Ошибка сохранения')
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (id) => {
    try {
      await api.delete(`${url}/${id}`)
      message.success('Удалено')
      setData(prev => prev.filter(item => item.id !== id))
    } catch (e) {
      message.error(e.response?.data?.detail || 'Ошибка удаления')
    }
  }

  const actionColumn = {
    title: '',
    width: 90,
    fixed: 'right',
    render: (_, record) => (
      <Space>
        <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)} />
        <Popconfirm
          title="Удалить запись?"
          description="Убедитесь что запись не используется в перевозках"
          onConfirm={() => handleDelete(record.id)}
          okText="Удалить"
          okButtonProps={{ danger: true }}
          cancelText="Отмена"
        >
          <Button size="small" icon={<DeleteOutlined />} danger />
        </Popconfirm>
      </Space>
    ),
  }

  return (
    <div>
      <div style={{ marginBottom: 12 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
          Добавить
        </Button>
      </div>

      <Table
        dataSource={data}
        columns={[...tableColumns, actionColumn]}
        rowKey="id"
        loading={loading}
        size="small"
        pagination={{ pageSize: 15, showTotal: total => `Всего: ${total}` }}
      />

      <Modal
        title={modal.record ? 'Редактировать' : 'Добавить'}
        open={modal.open}
        onOk={handleSave}
        onCancel={() => setModal({ open: false, record: null })}
        okText={modal.record ? 'Сохранить' : 'Добавить'}
        cancelText="Отмена"
        confirmLoading={saving}
        destroyOnClose
      >
        <Form form={form} layout="vertical" style={{ marginTop: 16 }}>
          {formFields.map(field => (
            <Form.Item
              key={field.name}
              name={field.name}
              label={field.label}
              rules={field.required
                ? [{ required: true, message: `Поле обязательно` }]
                : []}
            >
              {field.type === 'number' ? (
                <InputNumber
                  style={{ width: '100%' }}
                  min={field.min ?? 0}
                  max={field.max}
                  placeholder={field.placeholder}
                />
              ) : field.type === 'select' ? (
                <Select
                  options={field.options}
                  allowClear={!field.required}
                  placeholder={field.placeholder || `Выберите...`}
                />
              ) : (
                <Input placeholder={field.placeholder} />
              )}
            </Form.Item>
          ))}
        </Form>
      </Modal>
    </div>
  )
}


// ─── Конфигурации колонок и полей форм ───────────────────────────────────────

const TERMINAL_TYPE_OPTIONS = [
  { value: 'arrival', label: 'Прибытия' },
  { value: 'dropoff', label: 'Сдачи' },
]

const clientColumns = [
  { title: 'ID',                  dataIndex: 'id',         width: 55 },
  { title: 'Название',            dataIndex: 'name',       width: 240 },
  { title: 'Краткое название',    dataIndex: 'short_name', width: 180, render: v => v || '—' },
]
const clientFields = [
  { name: 'name',       label: 'Полное название',   required: true,  placeholder: 'ООО «Ромашка»' },
  { name: 'short_name', label: 'Краткое название',  required: false, placeholder: 'Ромашка' },
]

const terminalColumns = [
  { title: 'ID',          dataIndex: 'id',    width: 55 },
  { title: 'Название',    dataIndex: 'name',  width: 200 },
  { title: 'Город',       dataIndex: 'city',  width: 130, render: v => v || '—' },
  {
    title: 'Тип',
    dataIndex: 'type',
    width: 110,
    render: v => v === 'arrival'
      ? <Tag color="blue">Прибытия</Tag>
      : <Tag color="orange">Сдачи</Tag>,
  },
]
const terminalFields = [
  { name: 'name', label: 'Название',  required: true,  placeholder: 'СКПТ Новосибирск' },
  { name: 'city', label: 'Город',     required: false, placeholder: 'Новосибирск' },
  {
    name: 'type', label: 'Тип терминала', required: true,
    type: 'select', options: TERMINAL_TYPE_OPTIONS,
  },
]

const carrierColumns = [
  { title: 'ID',        dataIndex: 'id',           width: 55 },
  { title: 'Название',  dataIndex: 'name',         width: 220 },
  { title: 'Контакты',  dataIndex: 'contact_info', width: 260, render: v => v || '—' },
]
const carrierFields = [
  { name: 'name',         label: 'Название',  required: true,  placeholder: 'ПАО «ТрансКонтейнер»' },
  { name: 'contact_info', label: 'Контакты',  required: false, placeholder: '+7 (383) 123-45-67' },
]

const vehicleColumns = [
  { title: 'ID',          dataIndex: 'id',             width: 55 },
  { title: 'Номер а/м',   dataIndex: 'plate_number',   width: 140 },
  { title: 'Номер прицепа', dataIndex: 'trailer_number', width: 150, render: v => v || '—' },
  { title: 'Тип',         dataIndex: 'type',           width: 130, render: v => v || '—' },
]
const vehicleFields = [
  { name: 'plate_number',   label: 'Номер а/м',    required: true,  placeholder: 'А123БВ 54' },
  { name: 'trailer_number', label: 'Номер прицепа', required: false, placeholder: 'АА1234 54' },
  { name: 'type',           label: 'Тип ТС',       required: false, placeholder: 'Тентованный' },
]


// ─── Главный компонент ─────────────────────────────────────────────────────────

export default function ReferencesPage() {
  const [carriers, setCarriers] = useState([])

  // Загружаем перевозчиков для формы водителей (select)
  useEffect(() => {
    api.get('/api/carriers').then(res => setCarriers(res.data)).catch(() => {})
  }, [])

  const carrierOptions = carriers.map(c => ({ value: c.id, label: c.name }))

  const driverColumns = [
    { title: 'ID',          dataIndex: 'id',        width: 55 },
    { title: 'ФИО',         dataIndex: 'full_name', width: 220 },
    { title: 'Телефон',     dataIndex: 'phone',     width: 150, render: v => v || '—' },
    {
      title: 'Перевозчик',
      dataIndex: 'carrier_id',
      width: 180,
      render: id => {
        if (!id) return '—'
        const found = carriers.find(c => c.id === id)
        return found ? found.name : `ID:${id}`
      },
    },
  ]

  const driverFields = [
    { name: 'full_name',  label: 'ФИО',          required: true,  placeholder: 'Иванов Иван Иванович' },
    { name: 'phone',      label: 'Телефон',       required: false, placeholder: '+7 (913) 123-45-67' },
    {
      name: 'carrier_id', label: 'Перевозчик',  required: false,
      type: 'select', options: carrierOptions, placeholder: 'Не указан',
    },
  ]

  const tabs = [
    {
      key: 'clients',
      label: 'Клиенты',
      children: (
        <RefTable
          url="/api/clients"
          tableColumns={clientColumns}
          formFields={clientFields}
          entityLabel="клиенты"
        />
      ),
    },
    {
      key: 'terminals',
      label: 'Терминалы',
      children: (
        <RefTable
          url="/api/terminals"
          tableColumns={terminalColumns}
          formFields={terminalFields}
          entityLabel="терминалы"
        />
      ),
    },
    {
      key: 'carriers',
      label: 'Перевозчики',
      children: (
        <RefTable
          url="/api/carriers"
          tableColumns={carrierColumns}
          formFields={carrierFields}
          entityLabel="перевозчики"
        />
      ),
    },
    {
      key: 'drivers',
      label: 'Водители',
      children: (
        <RefTable
          url="/api/drivers"
          tableColumns={driverColumns}
          formFields={driverFields}
          entityLabel="водители"
        />
      ),
    },
    {
      key: 'vehicles',
      label: 'Транспорт',
      children: (
        <RefTable
          url="/api/vehicles"
          tableColumns={vehicleColumns}
          formFields={vehicleFields}
          entityLabel="транспорт"
        />
      ),
    },
  ]

  return (
    <Tabs
      type="card"
      items={tabs}
      style={{ background: 'white', padding: 16, borderRadius: 8 }}
    />
  )
}
