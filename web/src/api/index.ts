import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 15000,
})

export interface DramaItem {
  id: number
  channel_type: string
  title: string
  year: number | null
  episode_count: number | null
  episode_status: string | null
  cover_url: string
  douban_score: number | null
  genres: string[]
  region: string
  release_date: string | null
}

export interface DramaListResponse {
  total: number
  page: number
  page_size: number
  items: DramaItem[]
}

export interface OnlineUrl {
  platform: string
  episode_index: number | null
  url: string
}

export interface MagnetUrl {
  resolution: string | null
  episode_index: number | null
  display_name: string | null
  url: string
}

export interface CloudDrive {
  platform: string
  episode_index: number | null
  display_name: string | null
  url: string
}

export interface DramaDetail {
  id: number
  channel_type: string
  title: string
  year: number | null
  episode_count: number | null
  episode_status: string | null
  update_time: string | null
  release_date: string | null
  release_location: string | null
  duration: string | null
  cover_url: string
  douban_score: number | null
  douban_link: string | null
  imdb_score: number | null
  imdb_link: string | null
  mal_score: number | null
  mal_link: string | null
  rottentomatoes_score: number | null
  rottentomatoes_link: string | null
  synopsis: string | null
  origin_id: string
  created_at: string
  genres: string[]
  directors: string[]
  screenwriters: string[]
  actors: string[]
  regions: string[]
  languages: string[]
  aliases: string[]
  online_urls: OnlineUrl[]
  magnet_urls: MagnetUrl[]
  cloud_drives: CloudDrive[]
}

export interface ChannelData {
  name: string
  dramas: DramaItem[]
}

export interface HomeResponse {
  channels: ChannelData[]
}

export interface DramaListParams {
  channel?: string
  genre?: string
  year?: string | number
  region?: string
  language?: string
  sort?: string
  keyword?: string
  page?: number
  page_size?: number
}

// --- Search types ---

export interface SearchResultItem {
  id: number
  channel_type: string
  title: string
  year: number | null
  episode_count: number | null
  episode_status: string | null
  cover_url: string
  douban_score: number | null
  imdb_score: number | null
  synopsis: string | null
  genres: string[]
  region: string
  release_date: string | null
  directors: string[]
  screenwriters: string[]
  actors: string[]
}

export interface SearchResponse {
  total: number
  page: number
  page_size: number
  items: SearchResultItem[]
}

export interface SearchParams {
  keyword?: string
  director?: string
  screenwriter?: string
  actor?: string
  page?: number
  page_size?: number
}

export async function fetchDramas(params: DramaListParams): Promise<DramaListResponse> {
  const res = await api.get('/dramas', { params })
  return res.data
}

export async function fetchDramaDetail(id: number): Promise<DramaDetail> {
  const res = await api.get(`/dramas/${id}`)
  return res.data
}

export async function fetchHomeData(): Promise<HomeResponse> {
  const res = await api.get('/home')
  return res.data
}

export async function fetchSearchResults(params: SearchParams): Promise<SearchResponse> {
  const res = await api.get('/search', { params })
  return res.data
}

export default api
