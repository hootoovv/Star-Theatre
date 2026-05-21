import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/Home.vue'),
  },
  {
    path: '/search',
    name: 'Search',
    component: () => import('@/views/Search.vue'),
  },
  {
    path: '/:channel',
    name: 'Channel',
    component: () => import('@/views/Channel.vue'),
    beforeEnter: (to, from, next) => {
      const validChannels = ['电影', '电视剧', '短剧', '动漫', '综艺']
      const channel = to.params.channel as string
      if (validChannels.includes(channel)) {
        next()
      } else {
        // If not a valid channel, treat it as 404 or redirect to home
        next('/')
      }
    },
  },
  {
    path: '/drama/:id',
    name: 'Detail',
    component: () => import('@/views/Detail.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(_to, _from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    }
    return { top: 0 }
  },
})

export default router
