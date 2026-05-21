<template>
  <div class="drama-card" @click="goDetail">
    <div class="card-cover">
      <img
        :src="coverUrl"
        :alt="drama.title"
        loading="lazy"
        @error="handleImageError"
      />
      <div class="cover-badge">
        {{ badgeText }}
      </div>
    </div>
    <div class="card-info">
      <div class="info-title-row">
        <span class="info-title" :title="drama.title">{{ drama.title }}</span>
        <span v-if="drama.douban_score" class="info-rating">
          {{ drama.douban_score.toFixed(1) }}
        </span>
      </div>
      <div class="info-meta">
        {{ metaText }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import type { DramaItem } from '@/api'

const props = defineProps<{
  drama: DramaItem
}>()

const router = useRouter()

const coverUrl = computed(() => {
  if (props.drama.cover_url) {
    return props.drama.cover_url.startsWith('http')
      ? props.drama.cover_url
      : props.drama.cover_url
  }
  return '/placeholder.svg'
})

const badgeText = computed(() => {
  if (props.drama.channel_type === '电影') {
    return props.drama.episode_status || ''
  }
  if (props.drama.episode_count) {
    return `${props.drama.episode_count}集`
  }
  return props.drama.episode_status || ''
})

const metaText = computed(() => {
  const parts: string[] = []
  if (props.drama.year) parts.push(String(props.drama.year))
  if (props.drama.region) parts.push(props.drama.region)
  if (props.drama.genres && props.drama.genres.length) {
    parts.push(props.drama.genres.slice(0, 3).join(' '))
  }
  return parts.join(' · ')
})

function goDetail() {
  router.push(`/drama/${props.drama.id}`)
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
</script>

<style scoped>
.drama-card {
  cursor: pointer;
  border-radius: 8px;
  overflow: hidden;
  background-color: var(--bg-card);
  box-shadow: var(--card-shadow);
  transition: transform 0.25s ease, box-shadow 0.25s ease;
}

.drama-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--card-hover-shadow);
}

.card-cover {
  position: relative;
  width: 100%;
  padding-top: 133.33%; /* 3:4 ratio */
  overflow: hidden;
  background-color: #2c2c3e;
}

.card-cover img {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.3s ease;
}

.drama-card:hover .card-cover img {
  transform: scale(1.05);
}

.cover-badge {
  position: absolute;
  bottom: 8px;
  right: 8px;
  background-color: rgba(0, 0, 0, 0.75);
  color: #ffffff;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 4px;
  font-weight: 500;
}

.card-info {
  padding: 10px 12px 14px;
}

.info-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
}

.info-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
  min-width: 0;
}

.info-rating {
  font-size: 13px;
  font-weight: 700;
  color: #e6a23c;
  flex-shrink: 0;
}

.info-meta {
  font-size: 12px;
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
