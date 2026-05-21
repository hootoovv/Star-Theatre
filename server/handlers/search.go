package handlers

import (
	"net/http"
	"strconv"

	"startheatre/models"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

// SearchResultItem is a richer item for search results, including more detail fields
type SearchResultItem struct {
	ID             uint     `json:"id"`
	ChannelType    string   `json:"channel_type"`
	Title          string   `json:"title"`
	Year           *int     `json:"year"`
	EpisodeCount   *int     `json:"episode_count"`
	EpisodeStatus  *string  `json:"episode_status"`
	CoverURL       string   `json:"cover_url"`
	DoubanScore    *float64 `json:"douban_score"`
	IMDBScore      *float64 `json:"imdb_score"`
	Synopsis       *string  `json:"synopsis"`
	Genres         []string `json:"genres"`
	Region         string   `json:"region"`
	ReleaseDate    *string  `json:"release_date"`
	Directors      []string `json:"directors"`
	Screenwriters  []string `json:"screenwriters"`
	Actors         []string `json:"actors"`
}

// SearchResponse is the paginated response for search results
type SearchResponse struct {
	Total    int64              `json:"total"`
	Page     int                `json:"page"`
	PageSize int                `json:"page_size"`
	Items    []SearchResultItem `json:"items"`
}

// applySearchFilters applies search filters to a query
func applySearchFilters(query *gorm.DB, keyword, director, screenwriter, actor string) *gorm.DB {
	if keyword != "" {
		query = query.Where("drama.title LIKE ?", "%"+keyword+"%")
	}
	if director != "" {
		query = query.Joins("JOIN drama_director ON drama_director.drama_id = drama.id").
			Joins("JOIN director ON director.id = drama_director.director_id").
			Where("director.name = ?", director)
	}
	if screenwriter != "" {
		query = query.Joins("JOIN drama_screenwriter ON drama_screenwriter.drama_id = drama.id").
			Joins("JOIN screenwriter ON screenwriter.id = drama_screenwriter.screenwriter_id").
			Where("screenwriter.name = ?", screenwriter)
	}
	if actor != "" {
		query = query.Joins("JOIN drama_actor ON drama_actor.drama_id = drama.id").
			Joins("JOIN actor ON actor.id = drama_actor.actor_id").
			Where("actor.name = ?", actor)
	}
	return query
}

// SearchDramas handles GET /api/search
// Supports searching by keyword (title), director, screenwriter, and actor
func (h *DramaHandler) SearchDramas(c *gin.Context) {
	keyword := c.Query("keyword")
	director := c.Query("director")
	screenwriter := c.Query("screenwriter")
	actor := c.Query("actor")
	pageStr := c.DefaultQuery("page", "1")
	pageSizeStr := c.DefaultQuery("page_size", "10")

	page, _ := strconv.Atoi(pageStr)
	if page < 1 {
		page = 1
	}
	pageSize, _ := strconv.Atoi(pageSizeStr)
	if pageSize < 1 {
		pageSize = 10
	}
	if pageSize > 100 {
		pageSize = 100
	}

	// --- Count total using COUNT(DISTINCT drama.id) ---
	countQuery := h.DB.Table("drama").
		Select("COUNT(DISTINCT drama.id)")
	countQuery = applySearchFilters(countQuery, keyword, director, screenwriter, actor)
	var total int64
	countQuery.Scan(&total)

	// --- Build data query: select all drama columns, GROUP BY to deduplicate from JOINs ---
	query := h.DB.Table("drama").
		Select("drama.*").
		Group("drama.id")
	query = applySearchFilters(query, keyword, director, screenwriter, actor)

	// Sort by created_at DESC
	query = query.Order("drama.created_at DESC")

	// Pagination
	offset := (page - 1) * pageSize
	query = query.Offset(offset).Limit(pageSize)

	// Execute query
	var dramas []models.Drama
	if err := query.Find(&dramas).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to search dramas"})
		return
	}

	// Build response items with all related data
	items := make([]SearchResultItem, 0, len(dramas))
	for _, d := range dramas {
		item := SearchResultItem{
			ID:            d.ID,
			ChannelType:   d.ChannelType,
			Title:         d.Title,
			Year:          d.Year,
			EpisodeCount:  d.EpisodeCount,
			EpisodeStatus: d.EpisodeStatus,
			CoverURL:      buildCoverURL(d.ChannelType, d.CoverFilename),
			DoubanScore:   d.DoubanScore,
			IMDBScore:     d.IMDBScore,
			Synopsis:      d.Synopsis,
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

		// Load directors
		var directors []models.Director
		h.DB.Model(&d).Association("Directors").Find(&directors)
		item.Directors = make([]string, 0, len(directors))
		for _, dir := range directors {
			item.Directors = append(item.Directors, dir.Name)
		}

		// Load screenwriters
		var screenwriters []models.Screenwriter
		h.DB.Model(&d).Association("Screenwriters").Find(&screenwriters)
		item.Screenwriters = make([]string, 0, len(screenwriters))
		for _, sw := range screenwriters {
			item.Screenwriters = append(item.Screenwriters, sw.Name)
		}

		// Load actors
		var actors []models.Actor
		h.DB.Model(&d).Association("Actors").Find(&actors)
		item.Actors = make([]string, 0, len(actors))
		for _, a := range actors {
			item.Actors = append(item.Actors, a.Name)
		}

		items = append(items, item)
	}

	c.JSON(http.StatusOK, SearchResponse{
		Total:    total,
		Page:     page,
		PageSize: pageSize,
		Items:    items,
	})
}
