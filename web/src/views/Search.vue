<template>
  <div class="search-page">
    <div class="search-inner">
      <!-- Top Bar: Back + Search Info -->
      <div class="top-bar">
        <button class="back-btn" @click="goBack">
          <el-icon><ArrowLeft /></el-icon>
          <span>返回</span>
        </button>
        <div class="search-info">
          <template v-if="searchType === 'keyword'">
            搜索"<span class="highlight">{{ searchLabel }}</span>"的结果
          </template>
          <template v-else-if="searchType === 'director'">
            导演"<span class="highlight">{{ searchLabel }}</span>"的影视作品
          </template>
          <template v-else-if="searchType === 'screenwriter'">
            编剧"<span class="highlight">{{ searchLabel }}</span>"的影视作品
          </template>
          <template v-else-if="searchType === 'actor'">
            演员"<span class="highlight">{{ searchLabel }}</span>"的影视作品
          </template>
          <span class="result-count">共 {{ total }} 部</span>
        </div>
      </div>

      <!-- Loading -->
      <div v-if="loading" class="loading-wrapper">
        <el-icon class="loading-icon" :size="32"><Loading /></el-icon>
        <p>搜索中...</p>
      </div>

      <!-- Results List -->
      <div v-if="!loading && results.length > 0" class="results-list">
        <div
          v-for="item in results"
          :key="item.id"
          class="result-card"
          @click="goDetail(item.id)"
        >
          <!-- Left: Cover -->
          <div class="card-cover">
            <img
              :src="getCoverUrl(item.cover_url)"
              :alt="item.title"
              loading="lazy"
              @error="handleImageError"
            />
          </div>
          <!-- Right: Info -->
          <div class="card-info">
            <!-- Title Row: Title + Channel Tag + Ratings -->
            <div class="card-title-row">
              <div class="title-left">
                <h2 class="card-title">{{ item.title }}</h2>
                <el-tag size="small" type="info" class="channel-tag">{{ item.channel_type }}</el-tag>
              </div>
              <span class="card-ratings">
                <span v-if="item.douban_score" class="rating-item">
                  <span class="rating-label">豆瓣</span>
                  <span class="rating-score">{{ item.douban_score.toFixed(1) }}</span>
                </span>
                <span v-if="item.imdb_score" class="rating-item">
                  <span class="rating-label">IMDB</span>
                  <span class="rating-score">{{ item.imdb_score.toFixed(1) }}</span>
                </span>
              </span>
            </div>
            <!-- Genre Tags Row -->
            <div v-if="item.genres && item.genres.length" class="card-genres">
              <el-tag v-for="g in item.genres.slice(0, 4)" :key="g" size="small" class="genre-tag">{{ g }}</el-tag>
            </div>
            <div v-if="item.synopsis" class="card-synopsis">
              {{ truncateSynopsis(item.synopsis) }}
            </div>
            <div v-if="item.directors && item.directors.length" class="card-row">
              <span class="row-label">导演：</span>
              <span class="row-value">
                <template v-for="(name, idx) in item.directors" :key="'d'+idx">
                  <span v-if="idx > 0" class="separator"> / </span>
                  <span
                    v-if="searchType === 'director' && name === searchLabel"
                    class="person-highlight"
                  >{{ name }}</span>
                  <a v-else class="person-link" @click.stop="searchPerson('director', name)">{{ name }}</a>
                </template>
              </span>
            </div>
            <div v-if="item.screenwriters && item.screenwriters.length" class="card-row">
              <span class="row-label">编剧：</span>
              <span class="row-value">
                <template v-for="(name, idx) in item.screenwriters" :key="'s'+idx">
                  <span v-if="idx > 0" class="separator"> / </span>
                  <span
                    v-if="searchType === 'screenwriter' && name === searchLabel"
                    class="person-highlight"
                  >{{ name }}</span>
                  <a v-else class="person-link" @click.stop="searchPerson('screenwriter', name)">{{ name }}</a>
                </template>
              </span>
            </div>
            <div v-if="item.actors && item.actors.length" class="card-row">
              <span class="row-label">演员：</span>
              <span class="row-value">
                <template v-for="(name, idx) in item.actors" :key="'a'+idx">
                  <span v-if="idx > 0" class="separator"> / </span>
                  <span
                    v-if="searchType === 'actor' && name === searchLabel"
                    class="person-highlight"
                  >{{ name }}</span>
                  <a v-else class="person-link" @click.stop="searchPerson('actor', name)">{{ name }}</a>
                </template>
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- Empty -->
      <div v-if="!loading && results.length === 0 && hasSearched" class="empty-wrapper">
        <el-empty description="未找到相关影视" />
      </div>

      <!-- Pagination -->
      <div class="pagination-wrapper" v-if="total > pageSize">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
          background
          @current-change="handlePageChange"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchSearchResults, type SearchResultItem } from '@/api'
import { ArrowLeft, Loading } from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()

const results = ref<SearchResultItem[]>([])
const total = ref(0)
const loading = ref(false)
const hasSearched = ref(false)
const currentPage = ref(1)
const pageSize = 10

const searchType = computed(() => {
  if (route.query.director) return 'director'
  if (route.query.screenwriter) return 'screenwriter'
  if (route.query.actor) return 'actor'
  return 'keyword'
})

const searchLabel = computed(() => {
  if (route.query.director) return route.query.director as string
  if (route.query.screenwriter) return route.query.screenwriter as string
  if (route.query.actor) return route.query.actor as string
  return (route.query.keyword as string) || ''
})

function getCoverUrl(url: string): string {
  if (url) {
    return url.startsWith('http') ? url : url
  }
  return '/placeholder.svg'
}

function truncateSynopsis(text: string): string {
  if (text.length <= 150) return text
  return text.substring(0, 150) + '...'
}

function goDetail(id: number) {
  router.push(`/drama/${id}`)
}

function goBack() {
  router.back()
}

function searchPerson(type: 'director' | 'screenwriter' | 'actor', name: string) {
  router.push({ path: '/search', query: { [type]: name } })
}

function handlePageChange(page: number) {
  currentPage.value = page
  doSearch()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

async function doSearch() {
  const params: Record<string, any> = {
    page: currentPage.value,
    page_size: pageSize,
  }

  if (route.query.keyword) params.keyword = route.query.keyword
  if (route.query.director) params.director = route.query.director
  if (route.query.screenwriter) params.screenwriter = route.query.screenwriter
  if (route.query.actor) params.actor = route.query.actor

  loading.value = true
  hasSearched.value = true
  try {
    const data = await fetchSearchResults(params)
    results.value = data.items || []
    total.value = data.total || 0
  } catch (err) {
    console.error('Search failed:', err)
    results.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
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

// Re-search when query params change
watch(
  () => route.query,
  () => {
    currentPage.value = 1
    doSearch()
  }
)

onMounted(() => {
  doSearch()
})
</script>

<style scoped>
.search-page {
  min-height: 60vh;
}

.search-inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px 24px 40px;
}

/* Top Bar */
.top-bar {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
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
  flex-shrink: 0;
}

.back-btn:hover {
  color: var(--accent-color);
  border-color: var(--accent-color);
  background-color: rgba(230, 162, 60, 0.08);
}

.search-info {
  font-size: 16px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.search-info .highlight {
  color: var(--accent-color);
  font-weight: 600;
}

.search-info .result-count {
  font-size: 13px;
  color: var(--text-muted);
}

/* Loading */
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

/* Results List */
.results-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* Result Card */
.result-card {
  display: flex;
  gap: 24px;
  background-color: var(--bg-card);
  border-radius: 12px;
  overflow: hidden;
  box-shadow: var(--card-shadow);
  cursor: pointer;
  transition: transform 0.25s ease, box-shadow 0.25s ease;
  padding: 20px;
}

.result-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--card-hover-shadow);
}

.card-cover {
  flex-shrink: 0;
  width: 160px;
}

.card-cover img {
  width: 100%;
  aspect-ratio: 3 / 4;
  object-fit: cover;
  border-radius: 8px;
  background-color: #2c2c3e;
}

.card-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.card-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.title-left {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  flex: 1;
}

.card-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.4;
  margin: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex-shrink: 1;
  min-width: 0;
}

.channel-tag {
  flex-shrink: 0;
}

.card-synopsis {
  font-size: 13px;
  line-height: 1.6;
  color: var(--text-muted);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card-row {
  font-size: 13px;
  line-height: 1.6;
  display: flex;
  align-items: flex-start;
}

.row-label {
  flex-shrink: 0;
  color: var(--text-muted);
  font-weight: 500;
}

.row-value {
  color: var(--text-primary);
  flex: 1;
  min-width: 0;
}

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

.person-highlight {
  color: #f56c6c;
  font-weight: 600;
  cursor: default;
}

.separator {
  color: var(--text-muted);
}

.card-genres {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.genre-tag {
  margin: 0;
}

.card-ratings {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-shrink: 0;
}

.rating-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.rating-label {
  font-size: 12px;
  color: var(--text-muted);
}

.rating-score {
  font-size: 16px;
  font-weight: 700;
  color: #e6a23c;
}

/* Empty */
.empty-wrapper {
  padding: 80px 0;
}

/* Pagination */
.pagination-wrapper {
  display: flex;
  justify-content: center;
  padding: 32px 0 16px;
}

/* Responsive */
@media (max-width: 768px) {
  .search-inner {
    padding: 16px 12px 32px;
  }

  .result-card {
    flex-direction: column;
    gap: 16px;
    padding: 16px;
  }

  .card-cover {
    width: 120px;
    align-self: center;
  }

  .card-title {
    font-size: 17px;
  }

  .card-title-row {
    flex-wrap: wrap;
  }

  .title-left {
    flex-wrap: wrap;
  }

  .top-bar {
    flex-wrap: wrap;
    gap: 12px;
  }

  .search-info {
    font-size: 14px;
  }
}
</style>
