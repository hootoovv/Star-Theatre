<template>
  <div class="home-page">
    <!-- Starry Sky Banner -->
    <section class="banner">
      <div class="stars stars-1"></div>
      <div class="stars stars-2"></div>
      <div class="stars stars-3"></div>
      <div class="banner-content">
        <h1 class="banner-title">星空剧场</h1>
        <p class="banner-subtitle">探索无限影视世界</p>
      </div>
    </section>

    <!-- Channel Sections -->
    <div class="channel-sections">
      <section v-for="channel in channels" :key="channel.name" class="channel-section">
        <div class="section-header">
          <h2 class="section-title">{{ channel.name }}</h2>
          <router-link :to="`/${channel.name}`" class="section-more">
            更多 <el-icon><ArrowRight /></el-icon>
          </router-link>
        </div>
        <div class="drama-grid">
          <DramaCard
            v-for="drama in channel.dramas"
            :key="drama.id"
            :drama="drama"
          />
        </div>
      </section>

      <!-- Loading state -->
      <div v-if="loading" class="loading-wrapper">
        <el-icon class="loading-icon" :size="32"><Loading /></el-icon>
        <p>加载中...</p>
      </div>

      <!-- Empty state -->
      <div v-if="!loading && channels.length === 0" class="empty-wrapper">
        <el-empty description="暂无数据" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { fetchHomeData, type ChannelData } from '@/api'
import DramaCard from '@/components/DramaCard.vue'
import { ArrowRight, Loading } from '@element-plus/icons-vue'

const channels = ref<ChannelData[]>([])
const loading = ref(true)

onMounted(async () => {
  try {
    const data = await fetchHomeData()
    channels.value = data.channels || []
  } catch (err) {
    console.error('Failed to fetch home data:', err)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.home-page {
  min-height: 60vh;
}

/* Banner */
.banner {
  position: relative;
  height: 240px;
  overflow: hidden;
  background: linear-gradient(135deg, #0c0c1d 0%, #1a1a3e 30%, #0f0c29 60%, #1a0a2e 100%);
  display: flex;
  align-items: center;
  justify-content: center;
}

.banner-content {
  position: relative;
  z-index: 2;
  text-align: center;
}

.banner-title {
  font-size: 56px;
  font-weight: 800;
  color: #ffffff;
  letter-spacing: 12px;
  text-shadow: 0 0 30px rgba(230, 162, 60, 0.4), 0 0 60px rgba(230, 162, 60, 0.2);
  margin-bottom: 12px;
}

.banner-subtitle {
  font-size: 18px;
  color: rgba(255, 255, 255, 0.6);
  letter-spacing: 6px;
}

/* Stars layers */
.stars {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.stars-1 {
  background-image:
    radial-gradient(2px 2px at 20px 30px, #ffffff, transparent),
    radial-gradient(2px 2px at 40px 70px, #ffffff, transparent),
    radial-gradient(1px 1px at 90px 40px, #ffffff, transparent),
    radial-gradient(1px 1px at 130px 80px, #ffffff, transparent),
    radial-gradient(2px 2px at 160px 30px, #ffffff, transparent),
    radial-gradient(1px 1px at 200px 60px, #ffffff, transparent),
    radial-gradient(2px 2px at 250px 20px, #ffffff, transparent),
    radial-gradient(1px 1px at 300px 90px, #ffffff, transparent),
    radial-gradient(2px 2px at 350px 50px, #ffffff, transparent),
    radial-gradient(1px 1px at 400px 10px, #ffffff, transparent),
    radial-gradient(1px 1px at 80px 120px, #ffffff, transparent),
    radial-gradient(2px 2px at 180px 150px, #ffffff, transparent),
    radial-gradient(1px 1px at 280px 110px, #ffffff, transparent),
    radial-gradient(2px 2px at 380px 140px, #ffffff, transparent),
    radial-gradient(1px 1px at 450px 170px, #ffffff, transparent),
    radial-gradient(1px 1px at 50px 190px, #ffffff, transparent),
    radial-gradient(2px 2px at 150px 210px, #ffffff, transparent),
    radial-gradient(1px 1px at 220px 250px, #ffffff, transparent),
    radial-gradient(2px 2px at 340px 230px, #ffffff, transparent),
    radial-gradient(1px 1px at 460px 280px, #ffffff, transparent);
  background-repeat: repeat;
  background-size: 500px 300px;
  animation: twinkle-1 4s ease-in-out infinite alternate;
}

.stars-2 {
  background-image:
    radial-gradient(1px 1px at 55px 45px, rgba(255,255,255,0.8), transparent),
    radial-gradient(1px 1px at 105px 95px, rgba(255,255,255,0.7), transparent),
    radial-gradient(1.5px 1.5px at 155px 15px, rgba(255,255,255,0.9), transparent),
    radial-gradient(1px 1px at 205px 105px, rgba(255,255,255,0.6), transparent),
    radial-gradient(1.5px 1.5px at 255px 65px, rgba(255,255,255,0.8), transparent),
    radial-gradient(1px 1px at 305px 135px, rgba(255,255,255,0.7), transparent),
    radial-gradient(1px 1px at 355px 25px, rgba(255,255,255,0.6), transparent),
    radial-gradient(1.5px 1.5px at 405px 85px, rgba(255,255,255,0.9), transparent),
    radial-gradient(1px 1px at 455px 155px, rgba(255,255,255,0.7), transparent),
    radial-gradient(1px 1px at 75px 175px, rgba(255,255,255,0.8), transparent),
    radial-gradient(1.5px 1.5px at 125px 225px, rgba(255,255,255,0.6), transparent),
    radial-gradient(1px 1px at 235px 195px, rgba(255,255,255,0.7), transparent),
    radial-gradient(1px 1px at 345px 265px, rgba(255,255,255,0.8), transparent),
    radial-gradient(1.5px 1.5px at 415px 205px, rgba(255,255,255,0.9), transparent),
    radial-gradient(1px 1px at 25px 295px, rgba(255,255,255,0.6), transparent);
  background-repeat: repeat;
  background-size: 480px 320px;
  animation: twinkle-2 6s ease-in-out infinite alternate;
}

.stars-3 {
  background-image:
    radial-gradient(3px 3px at 120px 80px, rgba(230, 162, 60, 0.6), transparent),
    radial-gradient(2.5px 2.5px at 320px 160px, rgba(230, 162, 60, 0.4), transparent),
    radial-gradient(3px 3px at 420px 40px, rgba(100, 149, 237, 0.5), transparent),
    radial-gradient(2.5px 2.5px at 70px 220px, rgba(230, 162, 60, 0.5), transparent),
    radial-gradient(3px 3px at 270px 280px, rgba(100, 149, 237, 0.4), transparent),
    radial-gradient(2px 2px at 170px 320px, rgba(255, 255, 255, 0.9), transparent),
    radial-gradient(2px 2px at 470px 310px, rgba(255, 255, 255, 0.8), transparent);
  background-repeat: repeat;
  background-size: 520px 350px;
  animation: twinkle-3 8s ease-in-out infinite alternate;
}

@keyframes twinkle-1 {
  0% { opacity: 1; }
  100% { opacity: 0.5; }
}

@keyframes twinkle-2 {
  0% { opacity: 0.6; }
  100% { opacity: 1; }
}

@keyframes twinkle-3 {
  0% { opacity: 0.7; }
  100% { opacity: 1; }
}

/* Channel Sections */
.channel-sections {
  max-width: 1400px;
  margin: 0 auto;
  padding: 0 24px;
}

.channel-section {
  margin-top: 36px;
  margin-bottom: 12px;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 2px solid var(--accent-color);
}

.section-title {
  font-size: 22px;
  font-weight: 700;
  color: var(--text-primary);
  position: relative;
}

.section-more {
  display: flex;
  align-items: center;
  gap: 4px;
  color: var(--text-muted);
  font-size: 14px;
  transition: color 0.2s;
}

.section-more:hover {
  color: var(--accent-color);
}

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

@media (max-width: 1200px) {
  .drama-grid {
    grid-template-columns: repeat(4, 1fr);
  }
}

@media (max-width: 900px) {
  .drama-grid {
    grid-template-columns: repeat(3, 1fr);
  gap: 14px;
  }
  .channel-sections {
    padding: 0 16px;
  }
}

@media (max-width: 768px) {
  .banner {
    height: 260px;
  }
  .banner-title {
    font-size: 36px;
    letter-spacing: 8px;
  }
  .banner-subtitle {
    font-size: 14px;
    letter-spacing: 4px;
  }
  .channel-sections {
    padding: 0 12px;
  }
  .drama-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;
  }
  .section-title {
    font-size: 18px;
  }
}

@media (max-width: 480px) {
  .drama-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
  }
}
</style>
