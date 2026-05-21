<template>
  <div class="channel-page">
    <div class="channel-inner">
      <!-- Filter Area -->
      <div class="filter-area">
        <!-- Genre Filter -->
        <div class="filter-row">
          <span class="filter-label">类型</span>
          <div class="filter-options">
            <span
              v-for="g in genreOptions"
              :key="g"
              class="filter-tag"
              :class="{ active: filters.genre === g }"
              @click="setFilter('genre', g)"
            >{{ g }}</span>
          </div>
        </div>

        <!-- Year Filter -->
        <div class="filter-row">
          <span class="filter-label">年份</span>
          <div class="filter-options">
            <span
              v-for="y in yearOptions"
              :key="y"
              class="filter-tag"
              :class="{ active: filters.year === y }"
              @click="setFilter('year', y)"
            >{{ y }}</span>
          </div>
        </div>

        <!-- Region Filter -->
        <div class="filter-row">
          <span class="filter-label">地区</span>
          <div class="filter-options">
            <span
              v-for="r in regionOptions"
              :key="r"
              class="filter-tag"
              :class="{ active: filters.region === r }"
              @click="setFilter('region', r)"
            >{{ r }}</span>
          </div>
        </div>

        <!-- Language Filter -->
        <div class="filter-row">
          <span class="filter-label">语言</span>
          <div class="filter-options">
            <span
              v-for="l in languageOptions"
              :key="l"
              class="filter-tag"
              :class="{ active: filters.language === l }"
              @click="setFilter('language', l)"
            >{{ l }}</span>
          </div>
        </div>
      </div>

      <!-- Sort Area -->
      <div class="sort-area">
        <span class="sort-label">排序</span>
        <span
          class="sort-option"
          :class="{ active: filters.sort === 'time' }"
          @click="setSort('time')"
        >时间</span>
        <span class="sort-divider">|</span>
        <span
          class="sort-option"
          :class="{ active: filters.sort === 'rating' }"
          @click="setSort('rating')"
        >评分</span>
        <span class="result-count">共 {{ total }} 部</span>
      </div>

      <!-- Drama Grid -->
      <div class="drama-grid" v-if="dramas.length > 0">
        <DramaCard
          v-for="drama in dramas"
          :key="drama.id"
          :drama="drama"
        />
      </div>

      <!-- Loading -->
      <div v-if="loading" class="loading-wrapper">
        <el-icon class="loading-icon" :size="32"><Loading /></el-icon>
        <p>加载中...</p>
      </div>

      <!-- Empty -->
      <div v-if="!loading && dramas.length === 0" class="empty-wrapper">
        <el-empty description="暂无影视资源" />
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
import { ref, reactive, computed, watch, onMounted, onActivated } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchDramas, type DramaItem } from '@/api'
import DramaCard from '@/components/DramaCard.vue'
import { Loading } from '@element-plus/icons-vue'

defineOptions({ name: 'Channel' })

const route = useRoute()
const router = useRouter()

const dramas = ref<DramaItem[]>([])
const total = ref(0)
const loading = ref(false)
const currentPage = ref(1)
const pageSize = 32

const filters = reactive({
  genre: '全部',
  year: '全部',
  region: '全部',
  language: '全部',
  sort: 'time',
})

const channel = computed(() => route.params.channel as string)
const previousChannel = ref('')
const hasLoaded = ref(false)

// Genre options per channel
const genreMap: Record<string, string[]> = {
  '电影': ['全部', '剧情', '科幻', '动作', '喜剧', '爱情', '冒险', '儿童', '歌舞', '音乐', '奇幻', '动画', '恐怖', '惊悚', '丧尸', '战争', '传记', '纪录', '犯罪', '悬疑', '西部', '灾难', '古装', '武侠', '家庭', '短片', '校园', '文艺', '运动', '青春', '同性', '励志', '人性', '美食', '女性', '治愈', '历史'],
  '电视剧': ['全部', '剧情', '科幻', '动作', '喜剧', '爱情', '冒险', '儿童', '歌舞', '音乐', '奇幻', '动画', '恐怖', '惊悚', '丧尸', '战争', '传记', '纪录', '犯罪', '悬疑', '西部', '灾难', '古装', '武侠', '家庭', '短片', '校园', '文艺', '运动', '青春', '同性', '励志', '人性', '美食', '女性', '治愈', '历史'],
  '短剧': ['全部', '短剧', '古装', '复仇', '强者', '悬疑', '甜宠', '神豪', '穿越', '虐恋', '逆袭', '重生', '萌宝'],
  '动漫': ['全部', '剧情', '萌系', '科幻', '日常', '战斗', '战争', '热血', '机战', '游戏', '搞笑', '恋爱', '后宫', '百合', '基腐', '冒险', '儿童', '歌舞', '音乐', '奇幻', '恐怖', '惊悚', '犯罪', '悬疑', '西部', '灾难', '古装', '武侠', '泡面', '校园', '运动', '体育', '青春', '美食', '治愈', '致郁', '励志', '历史', '其他'],
  '综艺': ['全部', '真人秀', '脱口秀', '选秀', '情感', '喜剧', '访谈', '播报', '旅游', '音乐', '美食', '纪实', '曲艺', '生活', '游戏', '财经', '求职', '体育', 'MV', '纪录'],
}

const genreOptions = computed(() => genreMap[channel.value] || genreMap['电影'])

const yearOptions = ['全部', '2026', '2025', '2024', '2023', '2022', '2021', '2020', '2019', '2018', '2017', '2016', '2015', '2014', '2013', '2012', '2011', '2010', '更早']

const regionOptions = ['全部', '大陆', '香港', '台湾', '日本', '韩国', '泰国', '美国', '英国', '法国', '德国', '印度', '丹麦', '瑞典', '荷兰', '加拿大', '俄罗斯', '意大利', '比利时', '西班牙', '澳大利亚', '其他']

const languageOptions = ['全部', '国语', '粤语', '英语', '法语', '日语', '韩语', '泰语', '德语', '俄语', '闽南语', '丹麦语', '波兰语', '瑞典语', '印地语', '挪威语', '意大利语', '西班牙语', '无对白', '其他']

function setFilter(key: string, value: string) {
  (filters as any)[key] = value
  currentPage.value = 1
  loadData()
}

function setSort(sort: string) {
  filters.sort = sort
  currentPage.value = 1
  loadData()
}

function handlePageChange(page: number) {
  currentPage.value = page
  loadData()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

async function loadData() {
  loading.value = true
  try {
    const params: Record<string, any> = {
      channel: channel.value,
      page: currentPage.value,
      page_size: pageSize,
      sort: filters.sort,
    }
    if (filters.genre !== '全部') params.genre = filters.genre
    if (filters.year !== '全部') params.year = filters.year
    if (filters.region !== '全部') params.region = filters.region
    if (filters.language !== '全部') params.language = filters.language

    // Include keyword from query params
    const keyword = route.query.keyword as string
    if (keyword) params.keyword = keyword

    const data = await fetchDramas(params)
    dramas.value = data.items || []
    total.value = data.total || 0
    hasLoaded.value = true
  } catch (err) {
    console.error('Failed to fetch dramas:', err)
    dramas.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

// Watch route changes - only reset filters when channel actually changes
watch(
  () => route.params.channel,
  (newChannel) => {
    if (newChannel && newChannel !== previousChannel.value) {
      previousChannel.value = newChannel as string
      // Reset filters when channel changes
      filters.genre = '全部'
      filters.year = '全部'
      filters.region = '全部'
      filters.language = '全部'
      filters.sort = 'time'
      currentPage.value = 1
      loadData()
    }
  }
)

watch(
  () => route.query.keyword,
  () => {
    currentPage.value = 1
    loadData()
  }
)

onMounted(() => {
  previousChannel.value = channel.value
  loadData()
})

// When returning from detail page, onActivated fires but we don't need to reload
// because keep-alive preserved our state. Only reload if we haven't loaded yet.
onActivated(() => {
  if (!hasLoaded.value) {
    loadData()
  }
})
</script>

<style scoped>
.channel-page {
  min-height: 60vh;
}

.channel-inner {
  max-width: 1400px;
  margin: 0 auto;
  padding: 24px 24px 40px;
}

/* Filter Area */
.filter-area {
  background-color: var(--bg-card);
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 10px;
  box-shadow: var(--card-shadow);
}

.filter-row {
  display: flex;
  align-items: flex-start;
  margin-bottom: 12px;
  gap: 12px;
}

.filter-row:last-child {
  margin-bottom: 0;
}

.filter-label {
  flex-shrink: 0;
  width: 48px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  padding-top: 4px;
}

.filter-options {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  flex: 1;
}

.filter-tag {
  display: inline-block;
  padding: 2px 8px;
  font-size: 13px;
  color: var(--text-secondary);
  background-color: var(--tag-bg);
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
}

.filter-tag:hover {
  color: var(--accent-color);
  background-color: rgba(230, 162, 60, 0.1);
}

.filter-tag.active {
  color: #ffffff;
  background-color: var(--accent-color);
  font-weight: 500;
}

/* Sort Area */
.sort-area {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  margin-bottom: 20px;
  border-bottom: 1px solid var(--border-color);
}

.sort-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.sort-option {
  font-size: 14px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: color 0.2s;
}

.sort-option:hover {
  color: var(--accent-color);
}

.sort-option.active {
  color: var(--accent-color);
  font-weight: 600;
}

.sort-divider {
  color: var(--border-color);
}

.result-count {
  margin-left: auto;
  font-size: 13px;
  color: var(--text-muted);
}

/* Drama Grid */
.drama-grid {
  display: grid;
  grid-template-columns: repeat(8, 1fr);
  gap: 15px;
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

.pagination-wrapper {
  display: flex;
  justify-content: center;
  padding: 32px 0 16px;
}

@media (max-width: 1300px) {
  .drama-grid {
    grid-template-columns: repeat(5, 1fr);
  }
}

@media (max-width: 1000px) {
  .drama-grid {
    grid-template-columns: repeat(4, 1fr);
  }
  .channel-inner {
    padding: 16px 16px 32px;
  }
}

@media (max-width: 768px) {
  .drama-grid {
    grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  }
  .channel-inner {
    padding: 16px 12px 32px;
  }
}

@media (max-width: 520px) {
  .drama-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
  }
  .filter-area {
    padding: 12px;
  }
  .filter-tag {
    padding: 3px 8px;
    font-size: 12px;
  }
}
</style>
