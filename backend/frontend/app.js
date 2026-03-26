const elements = {
  targetUrl: document.querySelector('#targetUrl'),
  viewportWidth: document.querySelector('#viewportWidth'),
  viewportHeight: document.querySelector('#viewportHeight'),
  baseUrl: document.querySelector('#baseUrl'),
  apiKey: document.querySelector('#apiKey'),
  model: document.querySelector('#model'),
  temperature: document.querySelector('#temperature'),
  systemPrompt: document.querySelector('#systemPrompt'),
  userPrompt: document.querySelector('#userPrompt'),
  loadPageButton: document.querySelector('#loadPageButton'),
  extractButton: document.querySelector('#extractButton'),
  statusText: document.querySelector('#statusText'),
  snapshotContainer: document.querySelector('#snapshotContainer'),
  snapshotImage: document.querySelector('#snapshotImage'),
  selectionBox: document.querySelector('#selectionBox'),
  emptyHint: document.querySelector('#emptyHint'),
  regionText: document.querySelector('#regionText'),
  resultJson: document.querySelector('#resultJson'),
  sourceText: document.querySelector('#sourceText')
}

const state = {
  snapshotMeta: null,
  isDrawing: false,
  startX: 0,
  startY: 0,
  region: null
}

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

  const userPrompt = elements.userPrompt.value.trim()
  const baseUrl = elements.baseUrl.value.trim()
  const model = elements.model.value.trim()
  if (!userPrompt) {
    setStatus('请输入用户提示词', true)
    return
  }
  if (!baseUrl || !model) {
    setStatus('请填写模型地址和模型名称', true)
    return
  }

  const { width, height } = getViewport()
  setStatus('正在抽取区域文本并调用大模型...')
  elements.extractButton.disabled = true

  try {
    const response = await fetch('/api/region/extract', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url: elements.targetUrl.value.trim(),
        region: state.region,
        userPrompt,
        viewportWidth: width,
        viewportHeight: height,
        waitMs: 1000,
        maxElements: 300,
        llm: {
          baseUrl,
          apiKey: elements.apiKey.value.trim() || null,
          model,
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
    setStatus(
      `抽取完成，模型=${data.model}，区域文本节点=${data.sourceElementCount}`
    )
  } catch (error) {
    setStatus(`抽取失败: ${error.message}`, true)
  } finally {
    elements.extractButton.disabled = false
  }
}

const init = () => {
  bindSelectionEvents()
  elements.loadPageButton.addEventListener('click', loadSnapshot)
  elements.extractButton.addEventListener('click', extractRegionData)

  elements.baseUrl.value = 'https://api.openai.com/v1'
  elements.model.value = 'gpt-4o-mini'
  elements.targetUrl.value = 'https://example.com'
  elements.userPrompt.value =
    '提取该区域中的关键信息，输出 JSON 数组，每项包含 title、url、summary 字段。'
}

init()
