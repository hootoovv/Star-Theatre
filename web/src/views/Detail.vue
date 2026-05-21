<template>
  <div class="detail-page">
    <div class="detail-inner">
      <!-- Loading -->
      <div v-if="loading" class="loading-wrapper">
        <el-icon class="loading-icon" :size="32"><Loading /></el-icon>
        <p>加载中...</p>
      </div>

      <template v-if="!loading && drama">
        <!-- Back Button -->
        <div class="top-bar">
          <button class="back-btn" @click="goBack">
            <el-icon><ArrowLeft /></el-icon>
            <span>返回</span>
          </button>
        </div>

        <!-- Top Section: Cover + Info -->
        <div class="top-section">
          <div class="cover-wrapper">
            <img
              :src="coverUrl"
              :alt="drama.title"
              class="cover-image"
              @error="handleImageError"
            />
          </div>
          <div class="info-section">
            <h1 class="info-title">
              {{ drama.title }}
              <span v-if="drama.year" class="info-year">({{ drama.year }})</span>
            </h1>

            <div class="info-rows">
              <div v-if="drama.directors && drama.directors.length" class="info-row">
                <span class="info-label">导演</span>
                <span class="info-value">
                  <template v-for="(name, idx) in drama.directors" :key="'d'+idx">
                    <span v-if="idx > 0" class="person-separator"> / </span>
                    <a class="person-link" @click="searchPerson('director', name)">{{ name }}</a>
                  </template>
                </span>
              </div>
              <div v-if="drama.screenwriters && drama.screenwriters.length" class="info-row">
                <span class="info-label">编剧</span>
                <span class="info-value">
                  <template v-for="(name, idx) in drama.screenwriters" :key="'s'+idx">
                    <span v-if="idx > 0" class="person-separator"> / </span>
                    <a class="person-link" @click="searchPerson('screenwriter', name)">{{ name }}</a>
                  </template>
                </span>
              </div>
              <div v-if="drama.actors && drama.actors.length" class="info-row">
                <span class="info-label">演员</span>
                <span class="info-value actors-value">
                  <template v-for="(name, idx) in drama.actors" :key="'a'+idx">
                    <span v-if="idx > 0" class="person-separator"> / </span>
                    <a class="person-link" @click="searchPerson('actor', name)">{{ name }}</a>
                  </template>
                </span>
              </div>
              <div v-if="drama.genres && drama.genres.length" class="info-row">
                <span class="info-label">类型</span>
                <span class="info-value">
                  <el-tag
                    v-for="g in drama.genres"
                    :key="g"
                    size="small"
                    class="genre-tag"
                  >{{ g }}</el-tag>
                </span>
              </div>
              <div v-if="drama.regions && drama.regions.length" class="info-row">
                <span class="info-label">区域</span>
                <span class="info-value">{{ drama.regions.join(' / ') }}</span>
              </div>
              <div v-if="drama.release_date" class="info-row">
                <span class="info-label">上映</span>
                <span class="info-value">{{ drama.release_date }}</span>
              </div>
              <div v-if="drama.duration" class="info-row">
                <span class="info-label">片长</span>
                <span class="info-value">{{ drama.duration }}</span>
              </div>
              <div v-if="drama.aliases && drama.aliases.length" class="info-row">
                <span class="info-label">又名</span>
                <span class="info-value">{{ drama.aliases.join(' / ') }}</span>
              </div>
              <div class="info-row ratings-row">
                <span class="info-label">评分</span>
                <span class="info-value">
                  <el-link v-if="drama.douban_score" :href="drama.douban_link" target="_blank" class="rating-item">
                    <span class="rating-label">豆瓣</span>
                    <span class="rating-score">{{ drama.douban_score.toFixed(1) }}</span>
                  </el-link>
                  <el-link v-if="drama.imdb_score" :href="drama.imdb_link" target="_blank" class="rating-item">
                    <span class="rating-label">IMDB</span>
                    <span class="rating-score">{{ drama.imdb_score.toFixed(1) }}</span>
                  </el-link>
                  <el-link v-if="drama.mal_score" :href="drama.mal_link" target="_blank" class="rating-item">
                    <span class="rating-label">MAL</span>
                    <span class="rating-score">{{ drama.mal_score.toFixed(1) }}</span>
                  </el-link>
                  <el-link v-if="drama.rottentomatoes_score" :href="drama.rottentomatoes_link" target="_blank" class="rating-item">
                    <span class="rating-label">烂番茄</span>
                    <span class="rating-score">{{ drama.rottentomatoes_score }}%</span>
                  </el-link>
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- Synopsis -->
        <div v-if="drama.synopsis" class="synopsis-section">
          <h2 class="section-title">剧情简介</h2>
          <p class="synopsis-text">{{ drama.synopsis }}</p>
        </div>

        <!-- BT Downloads -->
        <div v-if="drama.magnet_urls && drama.magnet_urls.length" class="resource-section">
          <h2 class="section-title">BT下载区</h2>
          <el-tabs v-model="activeResolution" class="resource-tabs">
            <el-tab-pane
              v-for="res in resolutions"
              :key="res"
              :label="res"
              :name="res"
            >
              <div class="resource-list">
                <div
                  v-for="(item, idx) in getMagnetsByResolution(res)"
                  :key="idx"
                  class="resource-item"
                  @click="copyToClipboard(item.url, '磁力链接')"
                >
                  <el-icon class="resource-icon"><Link /></el-icon>
                  <span class="resource-name" :title="item.display_name ?? undefined">{{ item.display_name }}</span>
                  <el-icon class="copy-icon"><CopyDocument /></el-icon>
                </div>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>

        <!-- Online Play -->
        <div v-if="drama.online_urls && drama.online_urls.length" class="resource-section">
          <h2 class="section-title">在线播放区</h2>
          <el-tabs v-model="activePlatform" class="resource-tabs">
            <el-tab-pane
              v-for="plat in onlinePlatforms"
              :key="plat"
              :label="plat"
              :name="plat"
            >
              <div class="resource-list">
                <div
                  v-for="(item, idx) in getOnlineByPlatform(plat)"
                  :key="idx"
                  class="resource-item online-item"
                  @click="openUrl(item.url)"
                >
                  <el-icon class="resource-icon"><VideoPlay /></el-icon>
                  <span class="resource-name">第 {{ item.episode_index }} 集</span>
                  <el-icon class="open-icon"><Right /></el-icon>
                </div>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>

        <!-- Cloud Drives -->
        <div v-if="drama.cloud_drives && drama.cloud_drives.length" class="resource-section">
          <h2 class="section-title">网盘下载区</h2>
          <el-tabs v-model="activeCloudPlatform" class="resource-tabs">
            <el-tab-pane
              v-for="plat in cloudPlatforms"
              :key="plat"
              :label="plat"
              :name="plat"
            >
              <div class="resource-list">
                <div
                  v-for="(item, idx) in getCloudByPlatform(plat)"
                  :key="idx"
                  class="resource-item"
                  @click="copyToClipboard(item.url, '网盘链接')"
                >
                  <el-icon class="resource-icon"><FolderOpened /></el-icon>
                  <span class="resource-name" :title="item.display_name ?? undefined">{{ item.display_name }}</span>
                  <el-icon class="copy-icon"><CopyDocument /></el-icon>
                </div>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>
      </template>

      <!-- Not Found -->
      <div v-if="!loading && !drama" class="empty-wrapper">
        <el-empty description="未找到该影视信息" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchDramaDetail, type DramaDetail } from '@/api'
import { Loading, Link, CopyDocument, VideoPlay, Right, FolderOpened, ArrowLeft } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const route = useRoute()
const router = useRouter()
const drama = ref<DramaDetail | null>(null)
const loading = ref(false)
const activeResolution = ref('')
const activePlatform = ref('')
const activeCloudPlatform = ref('')

const coverUrl = computed(() => {
  if (drama.value?.cover_url) {
    return drama.value.cover_url.startsWith('http')
      ? drama.value.cover_url
      : drama.value.cover_url
  }
  return '/placeholder.svg'
})

const resolutions = computed(() => {
  if (!drama.value?.magnet_urls) return []
  const set = new Set(drama.value.magnet_urls.map(m => m.resolution || '默认'))
  const arr = Array.from(set)
  if (arr.length > 0 && !activeResolution.value) {
    activeResolution.value = arr[0]
  }
  return arr
})

const onlinePlatforms = computed(() => {
  if (!drama.value?.online_urls) return []
  const set = new Set(drama.value.online_urls.map(u => u.platform))
  const arr = Array.from(set)
  if (arr.length > 0 && !activePlatform.value) {
    activePlatform.value = arr[0]
  }
  return arr
})

const cloudPlatforms = computed(() => {
  if (!drama.value?.cloud_drives) return []
  const set = new Set(drama.value.cloud_drives.map(c => c.platform))
  const arr = Array.from(set)
  if (arr.length > 0 && !activeCloudPlatform.value) {
    activeCloudPlatform.value = arr[0]
  }
  return arr
})

function getMagnetsByResolution(res: string) {
  return (drama.value?.magnet_urls || [])
    .filter(m => (m.resolution || '默认') === res)
    .sort((a, b) => (a.episode_index || 0) - (b.episode_index || 0))
}

function getOnlineByPlatform(plat: string) {
  return (drama.value?.online_urls || [])
    .filter(u => u.platform === plat)
    .sort((a, b) => (a.episode_index || 0) - (b.episode_index || 0))
}

function getCloudByPlatform(plat: string) {
  return (drama.value?.cloud_drives || [])
    .filter(c => c.platform === plat)
    .sort((a, b) => (a.episode_index || 0) - (b.episode_index || 0))
}

function goBack() {
  router.back()
}

function searchPerson(type: 'director' | 'screenwriter' | 'actor', name: string) {
  router.push({ path: '/search', query: { [type]: name } })
}

async function loadDetail() {
  const id = Number(route.params.id)
  if (!id) return

  loading.value = true
  try {
    const data = await fetchDramaDetail(id)
    drama.value = data
    // Reset active tabs
    activeResolution.value = ''
    activePlatform.value = ''
    activeCloudPlatform.value = ''
  } catch (err) {
    console.error('Failed to fetch drama detail:', err)
    drama.value = null
  } finally {
    loading.value = false
  }
}

async function copyToClipboard(text: string, label: string) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success(`${label}已复制到剪贴板`)
  } catch {
    // Fallback
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.left = '-9999px'
    document.body.appendChild(ta)
    ta.select()
    document.execCommand('copy')
    document.body.removeChild(ta)
    ElMessage.success(`${label}已复制到剪贴板`)
  }
}

function openUrl(url: string) {
  window.open(url, '_blank', 'noopener,noreferrer')
}

function handleImageError(e: Event) {
  const img = e.target as HTMLImageElement
  img.src = 'data:image/svg+xml,' + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="400" viewBox="0 0 300 400">' +
    '<rect fill="#2c2c3e" width="300" height="400"/>' +
    '<text fill="#909399" font-size="16" x="50%" y="50%" dominant-baseline="middle" text-anchor="middle">暂无封面</text>' +
    '</svg>'
  )
}

watch(() => route.params.id, () => {
  loadDetail()
})

onMounted(() => {
  loadDetail()
})
</script>

<style scoped>
.detail-page {
  min-height: 60vh;
}

.detail-inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px 24px 40px;
}

.loading-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 0;
  color: var(--text-muted);
}

.loading-icon {
  animation: spin 1s linear infinite;
  margin-bottom: 12px;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.empty-wrapper {
  padding: 80px 0;
}

/* Top Bar */
.top-bar {
  margin-bottom: 16px;
}

.back-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  background-color: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  color: var(--text-primary);
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.back-btn:hover {
  color: var(--accent-color);
  border-color: var(--accent-color);
  background-color: rgba(230, 162, 60, 0.08);
}

/* Top Section */
.top-section {
  display: flex;
  gap: 32px;
  background-color: var(--bg-card);
  border-radius: 12px;
  padding: 28px;
  box-shadow: var(--card-shadow);
  margin-bottom: 28px;
}

.cover-wrapper {
  flex-shrink: 0;
  width: 240px;
}

.cover-image {
  width: 100%;
  border-radius: 8px;
  aspect-ratio: 3 / 4;
  object-fit: cover;
  background-color: #2c2c3e;
}

.info-section {
  flex: 1;
  min-width: 0;
}

.info-title {
  font-size: 26px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 20px;
  line-height: 1.4;
}

.info-year {
  font-weight: 400;
  color: var(--text-muted);
  font-size: 20px;
}

.info-rows {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

/* 所有信息行默认顶部对齐，保证长文本（如演员列表）正常展示 */
.info-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  font-size: 14px;
  line-height: 1.6;
}

/* 评分行单独设置为垂直居中对齐，让左侧"评分"标签与右侧多个评分项整体居中对齐 */
.ratings-row {
  align-items: center;
}

.info-label {
  flex-shrink: 0;
  width: 48px;
  color: var(--text-muted);
  font-weight: 500;
}

.info-value {
  color: var(--text-primary);
  flex: 1;
  min-width: 0;
}

.actors-value {
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
}

/* Person links */
.person-link {
  color: var(--link-color);
  cursor: pointer;
  text-decoration: none;
  transition: color 0.2s;
}

.person-link:hover {
  color: var(--accent-color);
  text-decoration: underline;
}

.person-separator {
  color: var(--text-muted);
}

.genre-tag {
  margin-right: 6px;
  margin-bottom: 4px;
}

.ratings-row {
  margin-top: 8px;
}

/* 评分项容器：保证内部 label 和 score 垂直居中 */
.info-value .rating-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-right: 20px;
  margin-bottom: 4px;
  line-height: 1; /* 避免额外行高影响垂直对齐 */
}

/* 确保 label 和 score 自身也保持垂直居中（后备方案） */
.rating-label,
.rating-score {
  display: inline-block;
  vertical-align: middle;
  line-height: 1.4;
}

.rating-label {
  color: var(--text-muted);
  font-size: 13px;
}

.rating-score {
  padding: 0 10px;
  font-weight: 700;
  color: #e6a23c;
  font-size: 16px;
}

/* Synopsis */
.synopsis-section {
  background-color: var(--bg-card);
  border-radius: 12px;
  padding: 24px 28px;
  box-shadow: var(--card-shadow);
  margin-bottom: 28px;
}

.section-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 16px;
  padding-bottom: 10px;
  border-bottom: 2px solid var(--accent-color);
  display: inline-block;
}

.synopsis-text {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-secondary);
  white-space: pre-wrap;
}

/* Resource Sections */
.resource-section {
  background-color: var(--bg-card);
  border-radius: 12px;
  padding: 24px 28px;
  box-shadow: var(--card-shadow);
  margin-bottom: 28px;
}

.resource-tabs {
  margin-top: 8px;
}

.resource-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 400px;
  overflow-y: auto;
  padding-right: 4px;
}

.resource-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  background-color: var(--bg-secondary);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.resource-item:hover {
  background-color: rgba(230, 162, 60, 0.1);
}

.resource-icon {
  color: var(--accent-color);
  flex-shrink: 0;
}

.resource-name {
  flex: 1;
  font-size: 13px;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

.copy-icon,
.open-icon {
  color: var(--text-muted);
  flex-shrink: 0;
  transition: color 0.2s;
}

.resource-item:hover .copy-icon,
.resource-item:hover .open-icon {
  color: var(--accent-color);
}

.online-item:hover {
  background-color: rgba(64, 158, 255, 0.1);
}

.online-item .resource-icon {
  color: #409eff;
}

.online-item:hover .open-icon {
  color: #409eff;
}

@media (max-width: 768px) {
  .top-section {
    flex-direction: column;
    align-items: center;
    padding: 20px;
    gap: 20px;
  }

  .cover-wrapper {
    width: 180px;
  }

  .info-section {
    width: 100%;
  }

  .info-title {
    font-size: 20px;
    text-align: center;
  }

  .detail-inner {
    padding: 16px 12px 32px;
  }

  .synopsis-section,
  .resource-section {
    padding: 16px;
  }
}
</style>
