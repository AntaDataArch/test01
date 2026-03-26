const elements = {
  targetUrl: document.querySelector('#targetUrl'),
  viewportWidth: document.querySelector('#viewportWidth'),
  viewportHeight: document.querySelector('#viewportHeight'),
  presetSelect: document.querySelector('#presetSelect'),
  presetName: document.querySelector('#presetName'),
  savePresetButton: document.querySelector('#savePresetButton'),
  deletePresetButton: document.querySelector('#deletePresetButton'),
  baseUrl: document.querySelector('#baseUrl'),
  apiKey: document.querySelector('#apiKey'),
  model: document.querySelector('#model'),
  temperature: document.querySelector('#temperature'),
  systemPrompt: document.querySelector('#systemPrompt'),
  userPrompt: document.querySelector('#userPrompt'),
  modeText: document.querySelector('#modeText'),
  modeDom: document.querySelector('#modeDom'),
  useLlm: document.querySelector('#useLlm'),
  domRulesPanel: document.querySelector('#domRulesPanel'),
  addRuleButton: document.querySelector('#addRuleButton'),
  rulesContainer: document.querySelector('#rulesContainer'),
  loadPageButton: document.querySelector('#loadPageButton'),
  extractButton: document.querySelector('#extractButton'),
  statusText: document.querySelector('#statusText'),
  snapshotContainer: document.querySelector('#snapshotContainer'),
  snapshotImage: document.querySelector('#snapshotImage'),
  selectionBox: document.querySelector('#selectionBox'),
  emptyHint: document.querySelector('#emptyHint'),
  regionText: document.querySelector('#regionText'),
  resultJson: document.querySelector('#resultJson'),
  sourceText: document.querySelector('#sourceText'),
  sourcePayload: document.querySelector('#sourcePayload')
}

const state = {
  snapshotMeta: null,
  isDrawing: false,
  startX: 0,
  startY: 0,
  region: null,
  fieldRules: []
}

const PRESET_STORAGE_KEY = 'llmCrawler.modelPresets.v1'

const setStatus = (message, isError = false) => {
  elements.statusText.textContent = message
  elements.statusText.style.color = isError ? '#dc2626' : '#334155'
}

const parseNumberInput = (value, fallback) => {
  const parsed = Number(value)
  if (Number.isNaN(parsed) || parsed <= 0) {
    return fallback
  }
  return parsed
}

const getViewport = () => {
  const width = parseNumberInput(elements.viewportWidth.value, 1366)
  const height = parseNumberInput(elements.viewportHeight.value, 900)
  return { width, height }
}

const getExtractionMode = () => (elements.modeDom.checked ? 'dom' : 'text')

const toggleModePanel = () => {
  if (getExtractionMode() === 'dom') {
    elements.domRulesPanel.classList.remove('hidden')
  } else {
    elements.domRulesPanel.classList.add('hidden')
  }
}

const resetSelection = () => {
  state.region = null
  elements.selectionBox.classList.add('hidden')
  elements.regionText.textContent = '未选择区域'
  elements.extractButton.disabled = true
}

const updateSelectionBox = (x1, y1, x2, y2) => {
  const containerRect = elements.snapshotContainer.getBoundingClientRect()
  const imageRect = elements.snapshotImage.getBoundingClientRect()

  const left = Math.max(Math.min(x1, x2), imageRect.left) - containerRect.left
  const top = Math.max(Math.min(y1, y2), imageRect.top) - containerRect.top
  const right = Math.min(Math.max(x1, x2), imageRect.right) - containerRect.left
  const bottom = Math.min(Math.max(y1, y2), imageRect.bottom) - containerRect.top

  const width = Math.max(1, right - left)
  const height = Math.max(1, bottom - top)

  elements.selectionBox.style.left = `${left + elements.snapshotContainer.scrollLeft}px`
  elements.selectionBox.style.top = `${top + elements.snapshotContainer.scrollTop}px`
  elements.selectionBox.style.width = `${width}px`
  elements.selectionBox.style.height = `${height}px`
  elements.selectionBox.classList.remove('hidden')
}

const computeRegionFromSelection = () => {
  const imageRect = elements.snapshotImage.getBoundingClientRect()
  const boxRect = elements.selectionBox.getBoundingClientRect()
  const scaleX = state.snapshotMeta.width / imageRect.width
  const scaleY = state.snapshotMeta.height / imageRect.height

  return {
    x: Math.max(0, (boxRect.left - imageRect.left) * scaleX),
    y: Math.max(0, (boxRect.top - imageRect.top) * scaleY),
    width: Math.max(2, boxRect.width * scaleX),
    height: Math.max(2, boxRect.height * scaleY)
  }
}

const bindSelectionEvents = () => {
  elements.snapshotContainer.addEventListener('mousedown', (event) => {
    if (!state.snapshotMeta || event.button !== 0) {
      return
    }
    const imageRect = elements.snapshotImage.getBoundingClientRect()
    if (
      event.clientX < imageRect.left ||
      event.clientX > imageRect.right ||
      event.clientY < imageRect.top ||
      event.clientY > imageRect.bottom
    ) {
      return
    }

    state.isDrawing = true
    state.startX = event.clientX
    state.startY = event.clientY
    updateSelectionBox(state.startX, state.startY, state.startX, state.startY)
  })

  window.addEventListener('mousemove', (event) => {
    if (!state.isDrawing) {
      return
    }
    updateSelectionBox(state.startX, state.startY, event.clientX, event.clientY)
  })

  window.addEventListener('mouseup', (event) => {
    if (!state.isDrawing) {
      return
    }
    state.isDrawing = false
    updateSelectionBox(state.startX, state.startY, event.clientX, event.clientY)
    const region = computeRegionFromSelection()
    if (region.width < 6 || region.height < 6) {
      resetSelection()
      setStatus('选择区域太小，请重新框选', true)
      return
    }
    state.region = region
    elements.regionText.textContent =
      `x=${Math.round(region.x)}, y=${Math.round(region.y)}, w=${Math.round(region.width)}, h=${Math.round(region.height)}`
    elements.extractButton.disabled = false
    setStatus('区域已选中，可执行抽取')
  })
}

const readPresets = () => {
  try {
    const raw = localStorage.getItem(PRESET_STORAGE_KEY)
    if (!raw) {
      return []
    }
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch (_error) {
    return []
  }
}

const writePresets = (presets) => {
  localStorage.setItem(PRESET_STORAGE_KEY, JSON.stringify(presets))
}

const renderPresetOptions = () => {
  const presets = readPresets()
  const options = ['<option value="">-- 请选择预设 --</option>']
  presets.forEach((preset) => {
    options.push(`<option value="${preset.name}">${preset.name}</option>`)
  })
  elements.presetSelect.innerHTML = options.join('')
}

const collectPresetFromForm = () => ({
  baseUrl: elements.baseUrl.value.trim(),
  apiKey: elements.apiKey.value.trim(),
  model: elements.model.value.trim(),
  temperature: parseFloat(elements.temperature.value || '0.1'),
  systemPrompt: elements.systemPrompt.value.trim()
})

const applyPresetToForm = (preset) => {
  elements.baseUrl.value = preset.baseUrl || ''
  elements.apiKey.value = preset.apiKey || ''
  elements.model.value = preset.model || ''
  elements.temperature.value = String(
    Number.isFinite(preset.temperature) ? preset.temperature : 0.1
  )
  elements.systemPrompt.value = preset.systemPrompt || ''
}

const saveCurrentPreset = () => {
  const name = elements.presetName.value.trim()
  if (!name) {
    setStatus('请输入预设名称', true)
    return
  }
  const preset = {
    name,
    ...collectPresetFromForm()
  }
  if (!preset.baseUrl || !preset.model) {
    setStatus('预设保存前请填写模型地址和模型名称', true)
    return
  }
  const presets = readPresets()
  const index = presets.findIndex((item) => item.name === name)
  if (index >= 0) {
    presets[index] = preset
  } else {
    presets.push(preset)
  }
  writePresets(presets)
  renderPresetOptions()
  elements.presetSelect.value = name
  setStatus(`预设已保存：${name}`)
}

const deleteSelectedPreset = () => {
  const name = elements.presetSelect.value
  if (!name) {
    setStatus('请先选择要删除的预设', true)
    return
  }
  const presets = readPresets().filter((item) => item.name !== name)
  writePresets(presets)
  renderPresetOptions()
  elements.presetSelect.value = ''
  setStatus(`已删除预设：${name}`)
}

const onPresetChange = () => {
  const name = elements.presetSelect.value
  if (!name) {
    return
  }
  const preset = readPresets().find((item) => item.name === name)
  if (!preset) {
    return
  }
  applyPresetToForm(preset)
  elements.presetName.value = preset.name
  setStatus(`已加载预设：${preset.name}`)
}

const renderRules = () => {
  const html = state.fieldRules
    .map(
      (rule, index) => `
      <div class="rule-row" data-index="${index}">
        <input class="text-input" data-key="name" value="${rule.name}" placeholder="字段名" />
        <input class="text-input" data-key="selector" value="${rule.selector}" placeholder=".title a" />
        <select class="text-input" data-key="type">
          <option value="text" ${rule.type === 'text' ? 'selected' : ''}>text</option>
          <option value="attr" ${rule.type === 'attr' ? 'selected' : ''}>attr</option>
          <option value="html" ${rule.type === 'html' ? 'selected' : ''}>html</option>
        </select>
        <input class="text-input" data-key="attr" value="${rule.attr || ''}" placeholder="href" />
        <button class="danger-btn" data-action="remove" type="button">删除</button>
      </div>
    `
    )
    .join('')
  elements.rulesContainer.innerHTML = html
}

const addRule = () => {
  state.fieldRules.push({
    name: `field_${state.fieldRules.length + 1}`,
    selector: '',
    type: 'text',
    attr: ''
  })
  renderRules()
}

const syncRulesFromDom = () => {
  const rows = elements.rulesContainer.querySelectorAll('.rule-row')
  const rules = []
  rows.forEach((row) => {
    const name = row.querySelector('[data-key="name"]').value.trim()
    const selector = row.querySelector('[data-key="selector"]').value.trim()
    const type = row.querySelector('[data-key="type"]').value
    const attr = row.querySelector('[data-key="attr"]').value.trim()
    if (!name || !selector) {
      return
    }
    rules.push({
      name,
      selector,
      type,
      attr: attr || null
    })
  })
  state.fieldRules = rules
}

const bindRuleEvents = () => {
  elements.addRuleButton.addEventListener('click', () => {
    addRule()
  })

  elements.rulesContainer.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-action="remove"]')
    if (!button) {
      return
    }
    const row = button.closest('.rule-row')
    if (!row) {
      return
    }
    const index = Number(row.dataset.index)
    state.fieldRules.splice(index, 1)
    renderRules()
  })

  elements.rulesContainer.addEventListener('input', () => {
    syncRulesFromDom()
  })
  elements.rulesContainer.addEventListener('change', () => {
    syncRulesFromDom()
  })
}

const loadSnapshot = async () => {
  const url = elements.targetUrl.value.trim()
  if (!url) {
    setStatus('请输入目标网址', true)
    return
  }

  const { width, height } = getViewport()
  setStatus('正在加载页面快照...')
  resetSelection()
  elements.resultJson.textContent = '{}'
  elements.sourceText.textContent = ''
  elements.sourcePayload.textContent = ''

  try {
    const response = await fetch('/api/region/snapshot', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url,
        viewportWidth: width,
        viewportHeight: height,
        waitMs: 1000
      })
    })
    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(errorText)
    }

    const data = await response.json()
    state.snapshotMeta = data
    elements.snapshotImage.src = `data:image/png;base64,${data.imageBase64}`
    elements.snapshotImage.style.display = 'block'
    elements.emptyHint.classList.add('hidden')
    setStatus('页面快照加载成功，请在中间区域拖拽框选')
  } catch (error) {
    setStatus(`加载失败: ${error.message}`, true)
  }
}

const extractRegionData = async () => {
  if (!state.snapshotMeta || !state.region) {
    setStatus('请先加载页面并框选区域', true)
    return
  }

  const mode = getExtractionMode()
  syncRulesFromDom()
  if (mode === 'dom' && state.fieldRules.length === 0) {
    setStatus('DOM 精准模式下请至少配置一条字段规则', true)
    return
  }

  const userPrompt = elements.userPrompt.value.trim()
  const useLlm = elements.useLlm.checked
  if (!userPrompt) {
    setStatus('请输入用户提示词', true)
    return
  }

  const baseUrl = elements.baseUrl.value.trim()
  const model = elements.model.value.trim()
  if (useLlm && (!baseUrl || !model)) {
    setStatus('启用大模型时，请填写模型地址和模型名称', true)
    return
  }

  const { width, height } = getViewport()
  const processText = useLlm ? '并调用大模型' : '，不调用大模型'
  setStatus(`正在抽取${mode === 'dom' ? 'DOM 字段' : '区域文本'}${processText}...`)
  elements.extractButton.disabled = true

  try {
    const response = await fetch('/api/region/extract', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url: elements.targetUrl.value.trim(),
        region: state.region,
        userPrompt,
        extractionMode: mode,
        fieldRules: state.fieldRules,
        useLlm,
        viewportWidth: width,
        viewportHeight: height,
        waitMs: 1000,
        maxElements: 300,
        llm: {
          baseUrl: baseUrl || 'http://invalid.local/v1',
          apiKey: elements.apiKey.value.trim() || null,
          model: model || 'disabled',
          temperature: parseFloat(elements.temperature.value || '0.1'),
          maxTokens: 1600,
          systemPrompt: elements.systemPrompt.value.trim() || null
        }
      })
    })
    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(errorText)
    }

    const data = await response.json()
    elements.resultJson.textContent = JSON.stringify(data.parsedJson, null, 2)
    elements.sourceText.textContent = data.extractedText || ''
    elements.sourcePayload.textContent = JSON.stringify(data.sourcePayload, null, 2)
    const llmText = data.llmUsed ? `模型=${data.model}` : '未启用模型'
    setStatus(`抽取完成，${llmText}，源节点=${data.sourceElementCount}`)
  } catch (error) {
    setStatus(`抽取失败: ${error.message}`, true)
  } finally {
    elements.extractButton.disabled = false
  }
}

const initDefaultPreset = () => {
  const presets = readPresets()
  if (presets.length > 0) {
    renderPresetOptions()
    return
  }
  const defaultPreset = {
    name: 'openai-default',
    baseUrl: 'https://api.openai.com/v1',
    apiKey: '',
    model: 'gpt-4o-mini',
    temperature: 0.1,
    systemPrompt: ''
  }
  writePresets([defaultPreset])
  renderPresetOptions()
}

const init = () => {
  bindSelectionEvents()
  bindRuleEvents()

  elements.loadPageButton.addEventListener('click', loadSnapshot)
  elements.extractButton.addEventListener('click', extractRegionData)
  elements.modeText.addEventListener('change', toggleModePanel)
  elements.modeDom.addEventListener('change', toggleModePanel)
  elements.presetSelect.addEventListener('change', onPresetChange)
  elements.savePresetButton.addEventListener('click', saveCurrentPreset)
  elements.deletePresetButton.addEventListener('click', deleteSelectedPreset)

  initDefaultPreset()
  elements.presetSelect.value = 'openai-default'
  onPresetChange()

  elements.targetUrl.value = 'https://example.com'
  elements.userPrompt.value =
    '提取该区域中的关键信息，输出 JSON 数组，每项包含 title、url、summary 字段。'

  state.fieldRules = [
    { name: 'title', selector: 'h1, h2, h3, .title', type: 'text', attr: '' },
    { name: 'url', selector: 'a', type: 'attr', attr: 'href' }
  ]
  renderRules()
  toggleModePanel()
}

init()
