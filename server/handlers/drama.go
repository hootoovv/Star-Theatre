package handlers

import (
        "net/http"
        "strconv"

        "startheatre/models"

        "github.com/gin-gonic/gin"
        "gorm.io/gorm"
)

type DramaHandler struct {
        DB *gorm.DB
}

func NewDramaHandler(db *gorm.DB) *DramaHandler {
        return &DramaHandler{DB: db}
}

// --- Response types ---

type DramaListItem struct {
        ID             uint     `json:"id"`
        ChannelType    string   `json:"channel_type"`
        Title          string   `json:"title"`
        Year           *int     `json:"year"`
        EpisodeCount   *int     `json:"episode_count"`
        EpisodeStatus  *string  `json:"episode_status"`
        CoverURL       string   `json:"cover_url"`
        DoubanScore    *float64 `json:"douban_score"`
        Genres         []string `json:"genres"`
        Region         string   `json:"region"`
        ReleaseDate    *string  `json:"release_date"`
}

type DramaListResponse struct {
        Total    int64           `json:"total"`
        Page     int             `json:"page"`
        PageSize int             `json:"page_size"`
        Items    []DramaListItem `json:"items"`
}

type DramaDetailResponse struct {
        ID                  uint     `json:"id"`
        ChannelType         string   `json:"channel_type"`
        Title               string   `json:"title"`
        Year                *int     `json:"year"`
        EpisodeCount        *int     `json:"episode_count"`
        EpisodeStatus       *string  `json:"episode_status"`
        UpdateTime          *string  `json:"update_time"`
        ReleaseDate         *string  `json:"release_date"`
        ReleaseLocation     *string  `json:"release_location"`
        Duration            *string  `json:"duration"`
        DoubanScore         *float64 `json:"douban_score"`
        DoubanLink          *string  `json:"douban_link"`
        IMDBScore           *float64 `json:"imdb_score"`
        IMDBLink            *string  `json:"imdb_link"`
        MALScore            *float64 `json:"mal_score"`
        MALLink             *string  `json:"mal_link"`
        RottenTomatoesScore *int     `json:"rottentomatoes_score"`
        RottenTomatoesLink  *string  `json:"rottentomatoes_link"`
        Synopsis            *string  `json:"synopsis"`
        CoverURL            string   `json:"cover_url"`
        OriginID            string   `json:"origin_id"`
        CreatedAt           string   `json:"created_at"`

        Directors     []string           `json:"directors"`
        Screenwriters []string           `json:"screenwriters"`
        Actors        []string           `json:"actors"`
        Genres        []string           `json:"genres"`
        Regions       []string           `json:"regions"`
        Languages     []string           `json:"languages"`
        Aliases       []string           `json:"aliases"`
        OnlineURLs    []OnlineURLItem    `json:"online_urls"`
        MagnetURLs    []MagnetURLItem    `json:"magnet_urls"`
        CloudDrives   []CloudDriveItem   `json:"cloud_drives"`
}

type OnlineURLItem struct {
        Platform     string `json:"platform"`
        EpisodeIndex *int   `json:"episode_index"`
        URL          string `json:"url"`
}

type MagnetURLItem struct {
        Resolution   *string `json:"resolution"`
        EpisodeIndex *int    `json:"episode_index"`
        DisplayName  *string `json:"display_name"`
        URL          string  `json:"url"`
}

type CloudDriveItem struct {
        Platform     string  `json:"platform"`
        EpisodeIndex *int    `json:"episode_index"`
        DisplayName  *string `json:"display_name"`
        URL          string  `json:"url"`
}

type HomeResponse struct {
        Channels []ChannelSection `json:"channels"`
}

type ChannelSection struct {
        Name   string          `json:"name"`
        Dramas []DramaListItem `json:"dramas"`
}

// buildCoverURL constructs the cover URL from channel_type and cover_filename
func buildCoverURL(channelType string, coverFilename *string) string {
        if coverFilename == nil || *coverFilename == "" {
                return ""
        }
        return "/images/" + channelType + "/" + *coverFilename
}

// ListDramas handles GET /api/dramas
func (h *DramaHandler) ListDramas(c *gin.Context) {
        // Parse query parameters
        channel := c.Query("channel")
        genre := c.Query("genre")
        yearStr := c.Query("year")
        region := c.Query("region")
        language := c.Query("language")
        sort := c.DefaultQuery("sort", "time")
        keyword := c.Query("keyword")
        pageStr := c.DefaultQuery("page", "1")
        pageSizeStr := c.DefaultQuery("page_size", "32")

        page, _ := strconv.Atoi(pageStr)
        if page < 1 {
                page = 1
        }
        pageSize, _ := strconv.Atoi(pageSizeStr)
        if pageSize < 1 {
                pageSize = 32
        }
        if pageSize > 100 {
                pageSize = 100
        }

        // Build base query
        query := h.DB.Model(&models.Drama{})

        // Apply filters
        if channel != "" {
                query = query.Where("drama.channel_type = ?", channel)
        }

        if keyword != "" {
                query = query.Where("drama.title LIKE ?", "%"+keyword+"%")
        }

        if yearStr != "" {
                year, err := strconv.Atoi(yearStr)
                if err == nil {
                        query = query.Where("drama.year = ?", year)
                }
        }

        // Genre filter - join through drama_genre and genre
        if genre != "" {
                query = query.Joins("JOIN drama_genre ON drama_genre.drama_id = drama.id").
                        Joins("JOIN genre ON genre.id = drama_genre.genre_id").
                        Where("genre.name = ?", genre)
        }

        // Region filter - join through drama_region and region
        if region != "" {
                query = query.Joins("JOIN drama_region ON drama_region.drama_id = drama.id").
                        Joins("JOIN region ON region.id = drama_region.region_id").
                        Where("region.name = ?", region)
        }

        // Language filter - join through drama_language and language
        if language != "" {
                query = query.Joins("JOIN drama_language ON drama_language.drama_id = drama.id").
                        Joins("JOIN language ON language.id = drama_language.language_id").
                        Where("language.name = ?", language)
        }

        // Count total
        var total int64
        query.Count(&total)

        // Apply sorting
        switch sort {
        case "rating":
                query = query.Order("COALESCE(drama.douban_score, 0) DESC")
        default:
                query = query.Order("drama.created_at DESC")
        }

        // Pagination
        offset := (page - 1) * pageSize
        query = query.Offset(offset).Limit(pageSize)

        // Execute query
        var dramas []models.Drama
        if err := query.Find(&dramas).Error; err != nil {
                c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to query dramas"})
                return
        }

        // Build response items with genres and region
        items := make([]DramaListItem, 0, len(dramas))
        for _, d := range dramas {
                item := DramaListItem{
                        ID:            d.ID,
                        ChannelType:   d.ChannelType,
                        Title:         d.Title,
                        Year:          d.Year,
                        EpisodeCount:  d.EpisodeCount,
                        EpisodeStatus: d.EpisodeStatus,
                        CoverURL:      buildCoverURL(d.ChannelType, d.CoverFilename),
                        DoubanScore:   d.DoubanScore,
                        ReleaseDate:   d.ReleaseDate,
                }

                // Load genres for this drama
                var genres []models.Genre
                h.DB.Model(&d).Association("Genres").Find(&genres)
                item.Genres = make([]string, 0, len(genres))
                for _, g := range genres {
                        item.Genres = append(item.Genres, g.Name)
                }

                // Load first region for this drama
                var regions []models.Region
                h.DB.Model(&d).Association("Regions").Find(&regions)
                if len(regions) > 0 {
                        item.Region = regions[0].Name
                }

                items = append(items, item)
        }

        c.JSON(http.StatusOK, DramaListResponse{
                Total:    total,
                Page:     page,
                PageSize: pageSize,
                Items:    items,
        })
}

// GetDramaDetail handles GET /api/dramas/:id
func (h *DramaHandler) GetDramaDetail(c *gin.Context) {
        idStr := c.Param("id")
        id, err := strconv.ParseUint(idStr, 10, 64)
        if err != nil {
                c.JSON(http.StatusBadRequest, gin.H{"error": "Invalid drama ID"})
                return
        }

        var drama models.Drama
        if err := h.DB.First(&drama, id).Error; err != nil {
                if err == gorm.ErrRecordNotFound {
                        c.JSON(http.StatusNotFound, gin.H{"error": "Drama not found"})
                        return
                }
                c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to query drama"})
                return
        }

        // Load all related data
        var directors []models.Director
        h.DB.Model(&drama).Association("Directors").Find(&directors)

        var screenwriters []models.Screenwriter
        h.DB.Model(&drama).Association("Screenwriters").Find(&screenwriters)

        var actors []models.Actor
        h.DB.Model(&drama).Association("Actors").Find(&actors)

        var genres []models.Genre
        h.DB.Model(&drama).Association("Genres").Find(&genres)

        var regions []models.Region
        h.DB.Model(&drama).Association("Regions").Find(&regions)

        var languages []models.Language
        h.DB.Model(&drama).Association("Languages").Find(&languages)

        var aliases []models.Alias
        h.DB.Model(&drama).Association("Aliases").Find(&aliases)

        var onlineURLs []models.OnlineURL
        h.DB.Model(&drama).Association("OnlineURLs").Find(&onlineURLs)

        var magnetURLs []models.MagnetURL
        h.DB.Model(&drama).Association("MagnetURLs").Find(&magnetURLs)

        var cloudDrives []models.CloudDrive
        h.DB.Model(&drama).Association("CloudDrives").Find(&cloudDrives)

        // Build response
        resp := DramaDetailResponse{
                ID:                  drama.ID,
                ChannelType:         drama.ChannelType,
                Title:               drama.Title,
                Year:                drama.Year,
                EpisodeCount:        drama.EpisodeCount,
                EpisodeStatus:       drama.EpisodeStatus,
                UpdateTime:          drama.UpdateTime,
                ReleaseDate:         drama.ReleaseDate,
                ReleaseLocation:     drama.ReleaseLocation,
                Duration:            drama.Duration,
                DoubanScore:         drama.DoubanScore,
                DoubanLink:          drama.DoubanLink,
                IMDBScore:           drama.IMDBScore,
                IMDBLink:            drama.IMDBLink,
                MALScore:            drama.MALScore,
                MALLink:             drama.MALLink,
                RottenTomatoesScore: drama.RottenTomatoesScore,
                RottenTomatoesLink:  drama.RottenTomatoesLink,
                Synopsis:            drama.Synopsis,
                CoverURL:            buildCoverURL(drama.ChannelType, drama.CoverFilename),
                OriginID:            drama.OriginID,
                CreatedAt:           drama.CreatedAt.Format("2006-01-02T15:04:05Z07:00"),

                Directors:     make([]string, 0, len(directors)),
                Screenwriters: make([]string, 0, len(screenwriters)),
                Actors:        make([]string, 0, len(actors)),
                Genres:        make([]string, 0, len(genres)),
                Regions:       make([]string, 0, len(regions)),
                Languages:     make([]string, 0, len(languages)),
                Aliases:       make([]string, 0, len(aliases)),
                OnlineURLs:    make([]OnlineURLItem, 0, len(onlineURLs)),
                MagnetURLs:    make([]MagnetURLItem, 0, len(magnetURLs)),
                CloudDrives:   make([]CloudDriveItem, 0, len(cloudDrives)),
        }

        for _, d := range directors {
                resp.Directors = append(resp.Directors, d.Name)
        }
        for _, s := range screenwriters {
                resp.Screenwriters = append(resp.Screenwriters, s.Name)
        }
        for _, a := range actors {
                resp.Actors = append(resp.Actors, a.Name)
        }
        for _, g := range genres {
                resp.Genres = append(resp.Genres, g.Name)
        }
        for _, r := range regions {
                resp.Regions = append(resp.Regions, r.Name)
        }
        for _, l := range languages {
                resp.Languages = append(resp.Languages, l.Name)
        }
        for _, a := range aliases {
                resp.Aliases = append(resp.Aliases, a.AliasName)
        }
        for _, o := range onlineURLs {
                resp.OnlineURLs = append(resp.OnlineURLs, OnlineURLItem{
                        Platform:     o.Platform,
                        EpisodeIndex: o.EpisodeIndex,
                        URL:          o.URL,
                })
        }
        for _, m := range magnetURLs {
                resp.MagnetURLs = append(resp.MagnetURLs, MagnetURLItem{
                        Resolution:   m.Resolution,
                        EpisodeIndex: m.EpisodeIndex,
                        DisplayName:  m.DisplayName,
                        URL:          m.URL,
                })
        }
        for _, cd := range cloudDrives {
                resp.CloudDrives = append(resp.CloudDrives, CloudDriveItem{
                        Platform:     cd.Platform,
                        EpisodeIndex: cd.EpisodeIndex,
                        DisplayName:  cd.DisplayName,
                        URL:          cd.URL,
                })
        }

        c.JSON(http.StatusOK, resp)
}

// GetHome handles GET /api/home
func (h *DramaHandler) GetHome(c *gin.Context) {
        channels := []string{"电影", "电视剧", "综艺", "动漫", "短剧"}
        sections := make([]ChannelSection, 0, len(channels))

        for _, ch := range channels {
                var dramas []models.Drama
                if err := h.DB.Where("channel_type = ?", ch).
                        Order("created_at DESC").
                        Limit(16).
                        Find(&dramas).Error; err != nil {
                        c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to query home data"})
                        return
                }

                items := make([]DramaListItem, 0, len(dramas))
                for _, d := range dramas {
                        item := DramaListItem{
                                ID:            d.ID,
                                ChannelType:   d.ChannelType,
                                Title:         d.Title,
                                Year:          d.Year,
                                EpisodeCount:  d.EpisodeCount,
                                EpisodeStatus: d.EpisodeStatus,
                                CoverURL:      buildCoverURL(d.ChannelType, d.CoverFilename),
                                DoubanScore:   d.DoubanScore,
                                ReleaseDate:   d.ReleaseDate,
                        }

                        // Load genres
                        var genres []models.Genre
                        h.DB.Model(&d).Association("Genres").Find(&genres)
                        item.Genres = make([]string, 0, len(genres))
                        for _, g := range genres {
                                item.Genres = append(item.Genres, g.Name)
                        }

                        // Load first region
                        var regions []models.Region
                        h.DB.Model(&d).Association("Regions").Find(&regions)
                        if len(regions) > 0 {
                                item.Region = regions[0].Name
                        }

                        items = append(items, item)
                }

                sections = append(sections, ChannelSection{
                        Name:   ch,
                        Dramas: items,
                })
        }

        c.JSON(http.StatusOK, HomeResponse{
                Channels: sections,
        })
}
