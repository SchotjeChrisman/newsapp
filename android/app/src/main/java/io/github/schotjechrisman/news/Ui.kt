@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class, ExperimentalFoundationApi::class)

package io.github.schotjechrisman.news

import android.graphics.BitmapFactory
import android.os.Build
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MediumTopAppBar
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Shapes
import androidx.compose.material3.SuggestionChip
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.TopAppBarScrollBehavior
import androidx.compose.material3.TopAppBarState
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.ceil
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

@Composable
fun NewsTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    val context = LocalContext.current
    val colors = when {
        Build.VERSION.SDK_INT >= 31 -> if (dark) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        // Before Android 12 there are no wallpaper colors: a full blue scheme, so no slot falls back to Material's purple.
        dark -> darkColorScheme(
            primary = Color(0xFFAAC7FF), onPrimary = Color(0xFF0A305F),
            primaryContainer = Color(0xFF284777), onPrimaryContainer = Color(0xFFD6E3FF),
            secondary = Color(0xFFBEC6DC), onSecondary = Color(0xFF283141),
            secondaryContainer = Color(0xFF3E4759), onSecondaryContainer = Color(0xFFDAE2F9),
            tertiary = Color(0xFFDDBCE0), tertiaryContainer = Color(0xFF573E5C), onTertiaryContainer = Color(0xFFFAD8FD),
            background = Color(0xFF111318), onBackground = Color(0xFFE2E2E9),
            surface = Color(0xFF111318), onSurface = Color(0xFFE2E2E9),
            surfaceVariant = Color(0xFF44474E), onSurfaceVariant = Color(0xFFC4C6D0),
            outline = Color(0xFF8E9099), outlineVariant = Color(0xFF44474E),
            surfaceContainerLowest = Color(0xFF0C0E13), surfaceContainerLow = Color(0xFF191C20),
            surfaceContainer = Color(0xFF1D2024), surfaceContainerHigh = Color(0xFF282A2F),
            surfaceContainerHighest = Color(0xFF33353A),
        )
        else -> lightColorScheme(
            primary = Color(0xFF415F91), onPrimary = Color.White,
            primaryContainer = Color(0xFFD6E3FF), onPrimaryContainer = Color(0xFF284777),
            secondary = Color(0xFF565F71), onSecondary = Color.White,
            secondaryContainer = Color(0xFFDAE2F9), onSecondaryContainer = Color(0xFF3E4759),
            tertiary = Color(0xFF705575), tertiaryContainer = Color(0xFFFAD8FD), onTertiaryContainer = Color(0xFF573E5C),
            background = Color(0xFFF9F9FF), onBackground = Color(0xFF191C20),
            surface = Color(0xFFF9F9FF), onSurface = Color(0xFF191C20),
            surfaceVariant = Color(0xFFE0E2EC), onSurfaceVariant = Color(0xFF44474E),
            outline = Color(0xFF74777F), outlineVariant = Color(0xFFC4C6D0),
            surfaceContainerLowest = Color.White, surfaceContainerLow = Color(0xFFF3F3FA),
            surfaceContainer = Color(0xFFEDEDF4), surfaceContainerHigh = Color(0xFFE7E8EE),
            surfaceContainerHighest = Color(0xFFE2E2E9),
        )
    }
    val type = Typography()
    MaterialTheme(
        colorScheme = colors,
        shapes = Shapes(medium = RoundedCornerShape(16.dp), large = RoundedCornerShape(24.dp)),
        typography = type.copy(titleMedium = type.titleMedium.copy(fontSize = 17.sp, lineHeight = 23.sp, fontWeight = FontWeight.SemiBold)),
        content = content,
    )
}

/** Left, center and right, in the colors Ground News uses, readable on both grounds. */
@Composable
private fun leanColors(): List<Color> =
    if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) {
        listOf(Color(0xFF6F9EF5), Color(0xFF8A929C), Color(0xFFF07167))
    } else {
        listOf(Color(0xFF2F6FDB), Color(0xFFA3ABB5), Color(0xFFD6453D))
    }

private val clockFormat = DateTimeFormatter.ofPattern("EEE HH:mm", Locale.ENGLISH)
private val longDay = DateTimeFormatter.ofPattern("EEEE d MMMM", Locale.ENGLISH)
private val weekday = DateTimeFormatter.ofPattern("EEE", Locale.ENGLISH)
private val dateFormat = DateTimeFormatter.ofPattern("d MMM yyyy", Locale.ENGLISH)

fun clock(t: Instant): String = clockFormat.format(t.atZone(ZoneId.systemDefault()))

fun ago(t: Instant): String {
    val minutes = Duration.between(t, Instant.now()).toMinutes().coerceAtLeast(0)
    return when {
        minutes < 60 -> "$minutes min ago"
        minutes < 48 * 60 -> "${minutes / 60} h ago"
        minutes < 7 * 24 * 60 -> "${minutes / (24 * 60)} d ago"
        else -> dateFormat.format(t.atZone(ZoneId.systemDefault()))
    }
}

fun plural(n: Int, word: String, words: String = "${word}s") = if (n == 1) "1 $word" else "$n $words"

@Composable
private fun rememberOpener(): (String) -> Unit {
    val uris = LocalUriHandler.current
    return remember(uris) { { url -> runCatching { uris.openUri(url) } } }
}

@Composable
private fun BackButton(onBack: () -> Unit) {
    IconButton(onClick = onBack) { Icon(painterResource(R.drawable.ic_back), contentDescription = "Back") }
}

/** The app's three main places; a story, the feed status and the server setting open on top of them. */
private val places = listOf(
    Triple(Screen.Stories, "News", R.drawable.ic_notification),
    Triple(Screen.Report, "Report", R.drawable.ic_report),
    Triple(Screen.Search, "Search", R.drawable.ic_search),
)

/** A bar at the bottom on a phone held upright. */
@Composable
fun NavBar(current: Screen, onSelect: (Screen) -> Unit) {
    NavigationBar {
        places.forEach { (screen, label, icon) ->
            NavigationBarItem(
                selected = current == screen,
                onClick = { onSelect(screen) },
                icon = { Icon(painterResource(icon), contentDescription = null) },
                label = { Text(label) },
            )
        }
    }
}

/** A rail at the side on wide screens (a phone on its side, a tablet), which leaves the height to the news. */
@Composable
fun NavRail(current: Screen, onSelect: (Screen) -> Unit) {
    NavigationRail {
        Spacer(Modifier.weight(1f))
        places.forEach { (screen, label, icon) ->
            NavigationRailItem(
                selected = current == screen,
                onClick = { onSelect(screen) },
                icon = { Icon(painterResource(icon), contentDescription = null) },
                label = { Text(label) },
            )
        }
        Spacer(Modifier.weight(1f))
    }
}

/** Wide enough for the rail instead of the bottom bar. */
@Composable
fun wide() = with(LocalDensity.current) { LocalWindowInfo.current.containerSize.width.toDp() } >= 600.dp

/** Too short for a big title: a phone on its side. */
@Composable
private fun short() = with(LocalDensity.current) { LocalWindowInfo.current.containerSize.height.toDp() } < 480.dp

/** The title's scrolling: it shrinks as the page scrolls, except on a short screen, where the one-row bar stays put so
 *  its menu stays in reach. Turning the phone starts with the title open. */
@Composable
private fun titleScroll(state: TopAppBarState): TopAppBarScrollBehavior {
    val short = short()
    LaunchedEffect(short) { state.heightOffset = 0f }
    return if (short) TopAppBarDefaults.pinnedScrollBehavior(state) else TopAppBarDefaults.exitUntilCollapsedScrollBehavior(state)
}

/** A big title that shrinks as the page scrolls, on the page's own color; a small one when the screen is short. */
@Composable
private fun TitleBar(title: String, scroll: TopAppBarScrollBehavior, actions: @Composable () -> Unit = {}) {
    val ground = MaterialTheme.colorScheme.surface
    val colors = TopAppBarDefaults.topAppBarColors(containerColor = ground, scrolledContainerColor = ground)
    if (short()) {
        TopAppBar(title = { Text(title) }, actions = { actions() }, scrollBehavior = scroll, colors = colors)
    } else {
        MediumTopAppBar(title = { Text(title) }, actions = { actions() }, scrollBehavior = scroll, colors = colors)
    }
}

@Composable
fun StoriesScreen(
    news: News?,
    server: String,
    loading: Boolean,
    error: String?,
    tab: String,
    listState: (String) -> LazyListState,
    barState: TopAppBarState,
    onTab: (String) -> Unit,
    onRefresh: () -> Unit,
    onOpen: (Story) -> Unit,
    onFeeds: () -> Unit,
    onSettings: () -> Unit,
    onServer: () -> Unit,
    bottomBar: @Composable () -> Unit,
) {
    var menu by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val scroll = titleScroll(barState)
    Scaffold(
        topBar = {
            TitleBar("News", scroll) {
                IconButton(onClick = { menu = true }) { Icon(painterResource(R.drawable.ic_more), "More") }
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    DropdownMenuItem(text = { Text("Feed status") }, onClick = { menu = false; onFeeds() })
                    DropdownMenuItem(text = { Text("Settings") }, onClick = { menu = false; onSettings() })
                }
            }
        },
        bottomBar = bottomBar,
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        PullToRefreshBox(isRefreshing = loading, onRefresh = onRefresh, modifier = Modifier.fillMaxSize().padding(padding)) {
            if (news == null) {
                if (!loading) Empty(error ?: "No news yet.", onRefresh, onServer)
                return@PullToRefreshBox
            }
            val tabs = listOf("All") + news.tabs
            val pager = rememberPagerState(tabs.indexOf(tab).coerceAtLeast(0)) { tabs.size }
            // The pager alone moves between tabs: a tapped chip turns the page, and the tab follows the page it settles on.
            LaunchedEffect(pager.settledPage) { tabs.getOrNull(pager.settledPage)?.let(onTab) }
            // New tabs shift the pages, so the pager goes back to the tab's page (All once the tab is gone).
            LaunchedEffect(tabs) { pager.scrollToPage(tabs.indexOf(tab).coerceAtLeast(0)) }
            Column {
                TabChips(tabs, tabs.getOrElse(pager.targetPage) { "All" }) { scope.launch { pager.animateScrollToPage(tabs.indexOf(it)) } }
                HorizontalPager(pager, Modifier.weight(1f)) { page ->
                    val t = tabs[page]
                    // The busiest story's coverage normalises every section's lift (see sectionOrder).
                    val top = news.stories.maxOfOrNull { it.coverage }?.takeIf { it > 0 } ?: 1.0
                    // The title is closer to the list than pull-to-refresh: a pull first opens the title, then refreshes.
                    LazyColumn(
                        state = listState(t),
                        contentPadding = PaddingValues(bottom = 24.dp),
                        modifier = Modifier.fillMaxSize().nestedScroll(scroll.nestedScrollConnection),
                    ) {
                        if (error != null) item { Banner(error, Modifier.padding(16.dp, 4.dp)) }
                        if (t == "All") {
                            // The hero is the busiest story overall — the All list is already in that order. It is left out
                            // of the sections below so it never shows twice.
                            val hero = news.stories.firstOrNull()
                            hero?.let { h ->
                                item("hero") { HeroCard(server, h, "TOP STORY", Modifier.padding(16.dp, 4.dp, 16.dp, 0.dp)) { onOpen(h) } }
                            }
                            // A section per place and topic: its own stories, lifted, the first featured and the rest as headlines.
                            news.tabs.forEach { section ->
                                val secStories = news.stories.filter { section in it.tabs && it.id != hero?.id }
                                    .sortedWith(sectionOrder(section, top)).take(4)
                                if (secStories.isNotEmpty()) {
                                    item("sec-$section") {
                                        Column(Modifier.padding(16.dp, 24.dp, 16.dp, 0.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                                            SectionHeader(section, onSeeAll = { scope.launch { pager.animateScrollToPage(tabs.indexOf(section)) } })
                                            FeaturedRow(server, secStories[0]) { onOpen(secStories[0]) }
                                            secStories.drop(1).forEach { s ->
                                                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
                                                HeadlineRow(s) { onOpen(s) }
                                            }
                                        }
                                    }
                                }
                            }
                        } else {
                            val shown = news.stories.filter { t in it.tabs }.sortedWith(sectionOrder(t, top))
                            itemsIndexed(shown, key = { _, s -> s.id }) { i, s ->
                                if (i == 0) HeroCard(server, s, null, Modifier.padding(16.dp, 4.dp, 16.dp, 0.dp)) { onOpen(s) }
                                else FeaturedRow(server, s, Modifier.padding(16.dp, 18.dp, 16.dp, 0.dp)) { onOpen(s) }
                            }
                            if (shown.isEmpty()) {
                                item {
                                    Text(
                                        "No stories here in the last two days.",
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        modifier = Modifier.padding(20.dp, 16.dp),
                                    )
                                }
                            }
                        }
                        item {
                            Text(
                                "Updated ${clock(news.built)}",
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(20.dp, 24.dp, 20.dp, 0.dp),
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TabChips(tabs: List<String>, tab: String, onTab: (String) -> Unit) {
    // The chip before the chosen one leads the row, so a swipe to a tab past the edge brings its chip into sight.
    val first = (tabs.indexOf(tab) - 1).coerceAtLeast(0)
    val row = rememberLazyListState(first)
    LaunchedEffect(first) { row.animateScrollToItem(first) }
    LazyRow(
        state = row,
        modifier = Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surface),
        contentPadding = PaddingValues(16.dp, 4.dp, 16.dp, 8.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        items(tabs) { t -> FilterChip(selected = t == tab, onClick = { onTab(t) }, label = { Text(t) }) }
    }
}

@Composable
fun StoryCard(story: Story, modifier: Modifier = Modifier, onOpen: () -> Unit) {
    Card(
        onClick = onOpen,
        shape = MaterialTheme.shapes.large,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainer),
        modifier = modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(18.dp, 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                (story.tabs.take(2) + ago(story.updated)).joinToString(" · "),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.primary,
            )
            Text(story.headline, style = MaterialTheme.typography.titleMedium)
            story.summary?.let {
                Text(
                    it,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 3,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Row(Modifier.padding(top = 2.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(plural(story.sources, "source"), style = MaterialTheme.typography.labelLarge)
                if (story.lean.rated > 0) CoverageBar(story.lean, Modifier.weight(1f)) else Spacer(Modifier.weight(1f))
                if (story.updates.isNotEmpty()) {
                    Text(plural(story.updates.size, "update"), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

/** A story's places/topics and age, as a colored eyebrow above a card. */
private fun kicker(story: Story): String =
    (story.tabs.take(2) + ago(story.updated)).joinToString(" · ").uppercase(Locale.ENGLISH)

/** Orders a tab's stories the way the server lifts notable ones: a story's own lift in this tab, or its share of the
 *  busiest story's coverage, whichever is larger; coverage breaks ties. */
private fun sectionOrder(tab: String, top: Double): Comparator<Story> =
    compareByDescending<Story> { maxOf(it.coverage / top, it.lift[tab] ?: 0.0) }.thenByDescending { it.coverage }

/** Sources, lean bar and update count, the line under every headline. */
@Composable
private fun StoryMeta(story: Story, modifier: Modifier = Modifier) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(plural(story.sources, "source"), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (story.lean.rated > 0) CoverageBar(story.lean, Modifier.width(96.dp))
        if (story.updates.isNotEmpty()) {
            Text(plural(story.updates.size, "update"), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
        }
    }
}

/** The lead story: a big image, headline and summary. The eyebrow marks it as the day's top story on the All page. */
@Composable
fun HeroCard(server: String, story: Story, eyebrow: String?, modifier: Modifier = Modifier, onOpen: () -> Unit) {
    Column(modifier.fillMaxWidth().clickable(onClick = onOpen), verticalArrangement = Arrangement.spacedBy(9.dp)) {
        eyebrow?.let {
            Text(it, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.tertiary, letterSpacing = 0.1.sp)
        }
        Thumb(server, story.hero, Modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(MaterialTheme.shapes.large))
        Text(kicker(story), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
        Text(story.headline, style = MaterialTheme.typography.headlineSmall)
        story.summary?.let {
            Text(it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
        StoryMeta(story, Modifier.padding(top = 2.dp))
    }
}

/** A section's featured story: a thumbnail beside the headline, or headline-only when the story has no image. */
@Composable
fun FeaturedRow(server: String, story: Story, modifier: Modifier = Modifier, onOpen: () -> Unit) {
    Row(modifier.fillMaxWidth().clickable(onClick = onOpen), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
        story.hero?.let { Thumb(server, it, Modifier.size(116.dp, 92.dp).clip(MaterialTheme.shapes.medium)) }
        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(kicker(story), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
            Text(story.headline, style = MaterialTheme.typography.titleMedium, maxLines = 3, overflow = TextOverflow.Ellipsis)
            StoryMeta(story)
        }
    }
}

/** A follow-on story in a section: headline and a quiet meta line, no image. */
@Composable
fun HeadlineRow(story: Story, modifier: Modifier = Modifier, onOpen: () -> Unit) {
    Column(modifier.fillMaxWidth().clickable(onClick = onOpen), verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Text(story.headline, style = MaterialTheme.typography.bodyLarge.copy(fontWeight = FontWeight.SemiBold), maxLines = 2, overflow = TextOverflow.Ellipsis)
        Text(
            (story.tabs.take(1) + ago(story.updated) + plural(story.sources, "source")).joinToString(" · "),
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** A section's title with an optional "See all" that opens the section's own tab. */
@Composable
fun SectionHeader(title: String, onSeeAll: (() -> Unit)?, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
        Text(title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
        if (onSeeAll != null) {
            Text("See all", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary, modifier = Modifier.clickable(onClick = onSeeAll))
        }
    }
}

@Composable
fun CoverageBar(lean: Lean, modifier: Modifier = Modifier, height: Dp = 6.dp) {
    val colors = leanColors()
    Row(modifier.height(height).clip(CircleShape), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
        listOf(lean.left, lean.center, lean.right).forEachIndexed { i, n ->
            if (n > 0) Box(Modifier.weight(n.toFloat()).fillMaxHeight().background(colors[i]))
        }
    }
}

/** One item of a group that reads as one rounded block: the first and last items get the big corners. */
@Composable
private fun Segment(index: Int, count: Int, onClick: (() -> Unit)? = null, content: @Composable ColumnScope.() -> Unit) {
    val big = 20.dp
    val small = 6.dp
    val shape = RoundedCornerShape(
        topStart = if (index == 0) big else small, topEnd = if (index == 0) big else small,
        bottomEnd = if (index == count - 1) big else small, bottomStart = if (index == count - 1) big else small,
    )
    Surface(shape = shape, color = MaterialTheme.colorScheme.surfaceContainer, modifier = Modifier.fillMaxWidth().padding(bottom = 3.dp)) {
        Column(
            Modifier.then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier).padding(18.dp, 14.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
            content = content,
        )
    }
}

@Composable
private fun SectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(text, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary, modifier = modifier)
}

@Composable
fun SearchScreen(
    query: String,
    onQuery: (String) -> Unit,
    onSearch: () -> Unit,
    results: List<Story>?,
    searching: Boolean,
    error: String?,
    listState: LazyListState,
    onOpen: (Story) -> Unit,
    bottomBar: @Composable () -> Unit,
) {
    val focus = remember { FocusRequester() }
    val keyboard = LocalSoftwareKeyboardController.current
    LaunchedEffect(Unit) { if (results == null) focus.requestFocus() }
    Scaffold(
        topBar = {
            Surface(
                shape = CircleShape,
                color = MaterialTheme.colorScheme.surfaceContainerHigh,
                modifier = Modifier
                    .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal))
                    .padding(16.dp, 8.dp)
                    .fillMaxWidth(),
            ) {
                Row(Modifier.padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(painterResource(R.drawable.ic_search), contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    val clear = Color.Transparent
                    TextField(
                        value = query,
                        onValueChange = onQuery,
                        placeholder = { Text("Search all stories") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { keyboard?.hide(); onSearch() }),
                        colors = TextFieldDefaults.colors(
                            focusedContainerColor = clear, unfocusedContainerColor = clear,
                            focusedIndicatorColor = clear, unfocusedIndicatorColor = clear,
                        ),
                        modifier = Modifier.weight(1f).focusRequester(focus),
                    )
                    if (query.isNotEmpty()) {
                        IconButton(onClick = { onQuery(""); focus.requestFocus() }) { Icon(painterResource(R.drawable.ic_close), "Clear") }
                    }
                }
            }
        },
        bottomBar = bottomBar,
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        // The keyboard covers the bottom bar, so the list keeps clear of the keyboard itself.
        LazyColumn(
            Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding).imePadding(),
            state = listState,
            contentPadding = PaddingValues(bottom = 16.dp),
        ) {
            if (searching) item { LinearProgressIndicator(Modifier.fillMaxWidth().padding(16.dp, 4.dp)) }
            if (error != null) item { Banner(error, Modifier.padding(16.dp, 4.dp)) }
            if (results.isNullOrEmpty()) {
                item {
                    Text(
                        if (results == null) "Searches every story since the server started: headlines, summaries, updates and " +
                            "article titles, Dutch ones too." else if (searching) "" else "No stories found.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(20.dp, 12.dp),
                    )
                }
            } else {
                items(results, key = { it.id }) { story -> StoryCard(story, Modifier.padding(16.dp, 5.dp)) { onOpen(story) } }
            }
        }
    }
}

@Composable
fun ReportScreen(
    report: Report?,
    server: String,
    heroOf: (Long) -> String?,
    listState: LazyListState,
    barState: TopAppBarState,
    onOpen: (Long) -> Unit,
    bottomBar: @Composable () -> Unit,
) {
    val scroll = titleScroll(barState)
    Scaffold(
        modifier = Modifier.nestedScroll(scroll.nestedScrollConnection),
        topBar = { TitleBar("Morning report", scroll) },
        bottomBar = bottomBar,
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        if (report == null) {
            Text(
                "No report yet. The first one comes at 05:30.",
                style = MaterialTheme.typography.bodyLarge,
                modifier = Modifier.padding(padding).padding(20.dp),
            )
            return@Scaffold
        }
        LazyColumn(Modifier.fillMaxSize().padding(padding), state = listState, contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 24.dp)) {
            item {
                Text(
                    longDay.format(report.day),
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(start = 4.dp, bottom = 12.dp),
                )
            }
            report.market?.let { item { MarketCard(it) } }
            report.sections.forEach { section ->
                // A section per place and topic: its lead story featured — with the live hero when it's still in the feed —
                // and the rest as headlines.
                item(key = section.title) {
                    Column(Modifier.padding(top = 24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        SectionHeader(section.title, onSeeAll = null)
                        section.stories.forEachIndexed { i, s ->
                            if (i == 0) {
                                ReportFeatured(server, heroOf(s.id), s) { onOpen(s.id) }
                            } else {
                                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
                                ReportHeadline(s) { onOpen(s.id) }
                            }
                        }
                    }
                }
            }
        }
    }
}

/** A report section's lead: a thumbnail (when the story is still live) beside its headline and gist. */
@Composable
private fun ReportFeatured(server: String, hero: String?, story: ReportStory, onOpen: () -> Unit) {
    Row(Modifier.fillMaxWidth().clickable(onClick = onOpen), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
        hero?.let { Thumb(server, it, Modifier.size(116.dp, 92.dp).clip(MaterialTheme.shapes.medium)) }
        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(story.headline, style = MaterialTheme.typography.titleMedium, maxLines = 3, overflow = TextOverflow.Ellipsis)
            Text(story.gist, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 3, overflow = TextOverflow.Ellipsis)
            Text(plural(story.sources, "source"), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
        }
    }
}

/** A follow-on report story: headline and gist, no image. */
@Composable
private fun ReportHeadline(story: ReportStory, onOpen: () -> Unit) {
    Column(Modifier.fillMaxWidth().clickable(onClick = onOpen), verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Text(story.headline, style = MaterialTheme.typography.bodyLarge.copy(fontWeight = FontWeight.SemiBold), maxLines = 2, overflow = TextOverflow.Ellipsis)
        Text(story.gist, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun MarketCard(market: Market) {
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    val (container, content) = when {
        market.change > 0 -> if (dark) Color(0xFF1B3D26) to Color(0xFF9CE0AE) else Color(0xFFD5F2DC) to Color(0xFF14592A)
        market.change < 0 -> if (dark) Color(0xFF4A1F1C) to Color(0xFFF5B7B1) else Color(0xFFFBDAD6) to Color(0xFF8C1D18)
        else -> MaterialTheme.colorScheme.surfaceContainerHighest to MaterialTheme.colorScheme.onSurface
    }
    Card(
        shape = MaterialTheme.shapes.large,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainer),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(Modifier.padding(18.dp, 16.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(
                    "${market.name} · ${weekday.format(market.date)} close",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text("%,.2f".format(Locale.ENGLISH, market.close), style = MaterialTheme.typography.headlineSmall)
            }
            Surface(shape = CircleShape, color = container, contentColor = content) {
                Text(
                    marketLine(market).removePrefix(market.name).trim(),
                    style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.padding(14.dp, 8.dp),
                )
            }
        }
    }
}

@Composable
private fun Empty(message: String, onRetry: () -> Unit, onServer: () -> Unit) {
    Column(
        Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(message, style = MaterialTheme.typography.bodyLarge)
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(onClick = onRetry) { Text("Try again") }
            OutlinedButton(onClick = onServer) { Text("Server") }
        }
    }
}

@Composable
private fun Banner(message: String, modifier: Modifier = Modifier) {
    Surface(
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.errorContainer,
        contentColor = MaterialTheme.colorScheme.onErrorContainer,
        modifier = modifier.fillMaxWidth(),
    ) {
        Text(message, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(16.dp, 12.dp))
    }
}

/** A rough read time from the English text, or null when there's barely anything to read. */
private fun readingMinutes(story: Story): Int? {
    val words = listOfNotNull(story.summary, story.background).sumOf { it.split(Regex("\\s+")).count { w -> w.isNotBlank() } }
    return if (words < 40) null else ceil(words / 200.0).toInt().coerceAtLeast(1)
}

/** The source count as an avatar, with how many sources and the read time: the line that makes it read as an article. */
@Composable
private fun Byline(story: Story) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Surface(
            shape = CircleShape,
            color = MaterialTheme.colorScheme.secondaryContainer,
            contentColor = MaterialTheme.colorScheme.onSecondaryContainer,
            modifier = Modifier.size(36.dp),
        ) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text("${story.sources}", style = MaterialTheme.typography.labelLarge)
            }
        }
        Column(verticalArrangement = Arrangement.spacedBy(1.dp)) {
            Text(
                if (story.sources == 1) "From one source" else "Compiled from ${story.sources} sources",
                style = MaterialTheme.typography.labelLarge,
            )
            Text(
                listOfNotNull("updated ${clock(story.updated)}", readingMinutes(story)?.let { "$it min read" }).joinToString(" · "),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
fun StoryScreen(story: Story, server: String, onBack: () -> Unit, onReader: (Article) -> Unit) {
    val open = rememberOpener()
    Scaffold(
        topBar = { TopAppBar(title = {}, navigationIcon = { BackButton(onBack) }) },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 24.dp)) {
            story.hero?.let { hash ->
                item { CachedImage(server, hash, Modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(MaterialTheme.shapes.large), crop = true) }
            }
            item {
                Column(Modifier.padding(start = 4.dp, end = 4.dp, top = 14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(
                        story.tabs.joinToString(" · ").uppercase(Locale.ENGLISH),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.primary,
                        letterSpacing = 0.1.sp,
                    )
                    Text(story.headline, style = MaterialTheme.typography.headlineSmall)
                    Byline(story)
                }
            }
            item { HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f), modifier = Modifier.padding(vertical = 16.dp)) }
            // The story reads as an article first: summary, a pull-quote, then the writer's background.
            story.summary?.let { summary ->
                item { Text(summary, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(horizontal = 4.dp)) }
            }
            story.quotes.firstOrNull()?.let { quote -> item { PullQuote(quote) { open(quote.url) } } }
            story.background?.let { background ->
                item { Text(background, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(4.dp, 16.dp, 4.dp, 0.dp)) }
            }
            item { Column(Modifier.padding(4.dp, 20.dp, 4.dp, 0.dp)) { Sources(story.summaryFrom, open) } }
            // Below the article: the aggregator view — how sources lean, live updates, and the full coverage list.
            item { SectionLabel("How the coverage leans", Modifier.padding(start = 4.dp, top = 24.dp, bottom = 8.dp)) }
            item { CoverageCard(story) }
            if (story.updates.isNotEmpty()) {
                item { SectionLabel("Updates", Modifier.padding(start = 4.dp, top = 24.dp, bottom = 8.dp)) }
                itemsIndexed(story.updates) { i, update ->
                    Segment(i, story.updates.size) {
                        Text(clock(update.at), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                        Text(update.text, style = MaterialTheme.typography.bodyMedium)
                        Sources(update.from, open)
                    }
                }
            }
            // The first quote is the pull-quote above; any others are kept here as opinion.
            story.quotes.drop(1).takeIf { it.isNotEmpty() }?.let { more ->
                item { SectionLabel("Opinion", Modifier.padding(start = 4.dp, top = 24.dp, bottom = 8.dp)) }
                items(more) { quote -> PullQuote(quote) { open(quote.url) } }
            }
            item {
                SectionLabel("Coverage · ${plural(story.articles.size, "article")}", Modifier.padding(start = 4.dp, top = 24.dp, bottom = 8.dp))
            }
            itemsIndexed(story.articles) { i, article ->
                ArticleSegment(article, i, story.articles.size, onReader = { onReader(article) }, onBrowser = { open(article.url) })
            }
        }
    }
}

@Composable
private fun CoverageCard(story: Story) {
    val lean = story.lean
    val colors = leanColors()
    Card(
        shape = MaterialTheme.shapes.large,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainer),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(18.dp, 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("${story.sources}", style = MaterialTheme.typography.headlineMedium, color = MaterialTheme.colorScheme.primary)
                Text(
                    if (story.sources == 1) "source" else "independent sources",
                    style = MaterialTheme.typography.bodyLarge,
                    modifier = Modifier.padding(bottom = 4.dp),
                )
            }
            if (lean.rated > 0) {
                CoverageBar(lean, Modifier.fillMaxWidth(), height = 10.dp)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    listOf("left" to lean.left, "center" to lean.center, "right" to lean.right).forEachIndexed { i, (name, n) ->
                        if (n > 0) Legend(colors[i], "$n $name")
                    }
                    (story.sources - lean.rated).takeIf { it > 0 }?.let { Legend(MaterialTheme.colorScheme.outlineVariant, "$it not rated") }
                }
            }
        }
    }
}

@Composable
private fun Legend(color: Color, text: String) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Box(Modifier.size(8.dp).background(color, CircleShape))
        Text(text, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** A quote set off by an accent bar: plain, not a card, so it reads as part of the article. */
@Composable
private fun PullQuote(quote: Quote, onSource: () -> Unit) {
    Row(
        Modifier.padding(4.dp, 18.dp, 4.dp, 4.dp).height(IntrinsicSize.Min),
        horizontalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Box(Modifier.width(3.dp).fillMaxHeight().clip(CircleShape).background(MaterialTheme.colorScheme.primary))
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("“${quote.text}”", style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Medium))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    quote.outlet + if (quote.translated) ", translated" else "",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = onSource) { Text("Source") }
            }
        }
    }
}

@Composable
private fun Sources(refs: List<Ref>, open: (String) -> Unit) {
    if (refs.isEmpty()) return
    var all by rememberSaveable { mutableStateOf(false) }
    val most = 6
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        (if (all) refs else refs.take(most)).forEach { ref ->
            SuggestionChip(onClick = { open(ref.url) }, label = { Text(ref.outlet) })
        }
        if (!all && refs.size > most) SuggestionChip(onClick = { all = true }, label = { Text("${refs.size - most} more") })
    }
}

@Composable
private fun ArticleSegment(article: Article, index: Int, count: Int, onReader: () -> Unit, onBrowser: () -> Unit) {
    val colors = leanColors()
    val dot = when (article.lean) {
        "left" -> colors[0]
        "center" -> colors[1]
        "right" -> colors[2]
        else -> MaterialTheme.colorScheme.outlineVariant
    }
    // The one place every source row routes: the in-app reader when the server stored the text, else the browser.
    Segment(index, count, onClick = { if (article.reader) onReader() else onBrowser() }) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Box(Modifier.size(8.dp).background(dot, CircleShape))
                Text(
                    article.outlet,
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.primary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f, fill = false),
                )
                if (article.reader) {
                    Icon(
                        painterResource(R.drawable.ic_notification),
                        contentDescription = "Readable in the app",
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(14.dp),
                    )
                }
                if (article.opinion) {
                    Surface(shape = CircleShape, color = MaterialTheme.colorScheme.tertiaryContainer, contentColor = MaterialTheme.colorScheme.onTertiaryContainer) {
                        Text("opinion", style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(8.dp, 2.dp))
                    }
                }
            }
            Text(clock(article.published), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Text(article.title, style = MaterialTheme.typography.bodyMedium)
    }
}

// Decoded images kept in memory, ~1/8 of the heap, sized by their byte count; dropped when the app is low on memory.
private val imageCache = object : android.util.LruCache<String, android.graphics.Bitmap>(
    (Runtime.getRuntime().maxMemory() / 8L).toInt().coerceAtLeast(4 * 1024 * 1024),
) {
    override fun sizeOf(key: String, value: android.graphics.Bitmap) = value.byteCount
}

private fun decodeDownscaled(bytes: ByteArray, maxWidth: Int): android.graphics.Bitmap? {
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
    var sample = 1
    while (bounds.outWidth > maxWidth * sample * 2) sample *= 2  // halve until the image is about maxWidth across
    return BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = sample })
}

/** A server-cached image by its content hash, fetched and downscaled off the main thread and kept in memory.
 *  Never blank: a neutral box holds the space while it loads or if it can't be fetched. */
@Composable
fun CachedImage(server: String, hash: String, modifier: Modifier = Modifier, crop: Boolean = false) {
    val bitmap by produceState<android.graphics.Bitmap?>(null, server, hash) {
        value = imageCache.get(hash) ?: withContext(Dispatchers.IO) {
            runCatching { decodeDownscaled(downloadBytes(server, "/api/image?h=$hash"), 1600) }.getOrNull()
        }?.also { imageCache.put(hash, it) }
    }
    val image = bitmap
    if (image != null) {
        // crop fills the caller's bounds (a fixed-size thumbnail or a fixed-ratio hero); otherwise the image keeps its
        // own shape across the full width.
        Image(
            image.asImageBitmap(),
            contentDescription = null,
            contentScale = if (crop) ContentScale.Crop else ContentScale.FillWidth,
            modifier = if (crop) modifier else modifier.fillMaxWidth(),
        )
    } else {
        Box((if (crop) modifier else modifier.fillMaxWidth().aspectRatio(16f / 9f)).background(MaterialTheme.colorScheme.surfaceVariant))
    }
}

/** A fixed-size, cropped, rounded thumbnail; a neutral box when the story has no image, so a row is never blank. */
@Composable
fun Thumb(server: String, hash: String?, modifier: Modifier) {
    if (hash != null) CachedImage(server, hash, modifier, crop = true)
    else Box(modifier.background(MaterialTheme.colorScheme.surfaceVariant))
}

/** An article's stored full text, in its original language, with the source always a tap away in the browser. */
@Composable
fun ReaderScreen(reader: Reader?, loading: Boolean, error: String?, server: String, url: String, onBack: () -> Unit, onRetry: () -> Unit) {
    val open = rememberOpener()
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(reader?.outlet ?: "", maxLines = 1, overflow = TextOverflow.Ellipsis) },
                navigationIcon = { BackButton(onBack) },
                // Always present, even while the body loads or if it fails: the source is from the article we opened.
                actions = { if (url.isNotBlank()) TextButton(onClick = { open(url) }) { Text("Browser") } },
            )
        },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        when {
            reader != null -> LazyColumn(
                Modifier.fillMaxSize().padding(padding),
                contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 24.dp),
            ) {
                reader.hero?.let { hash ->
                    item { CachedImage(server, hash, Modifier.padding(bottom = 12.dp).clip(MaterialTheme.shapes.large)) }
                }
                item {
                    Column(Modifier.padding(bottom = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Surface(
                            shape = CircleShape,
                            color = MaterialTheme.colorScheme.secondaryContainer,
                            contentColor = MaterialTheme.colorScheme.onSecondaryContainer,
                        ) {
                            Text(reader.lang.uppercase(Locale.ROOT), style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(10.dp, 3.dp))
                        }
                        Text(reader.title, style = MaterialTheme.typography.headlineSmall)
                        Text("${reader.outlet} · ${clock(reader.published)}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                items(reader.blocks) { block ->
                    when (block) {
                        is ReaderBlock.Paragraph ->
                            Text(block.text, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(vertical = 6.dp))
                        is ReaderBlock.Image ->
                            CachedImage(server, block.hash, Modifier.padding(vertical = 8.dp).clip(MaterialTheme.shapes.medium))
                    }
                }
                item {
                    OutlinedButton(onClick = { open(reader.url) }, modifier = Modifier.padding(top = 16.dp)) {
                        Text("Read the original at ${reader.outlet}")
                    }
                }
            }
            error != null -> Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) {
                Column(Modifier.padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text(error, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Button(onClick = onRetry) { Text("Try again") }
                }
            }
            else -> Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) {
                if (loading) LinearProgressIndicator(Modifier.fillMaxWidth().padding(32.dp))
            }
        }
    }
}

@Composable
fun FeedsScreen(feeds: List<Feed>, onBack: () -> Unit) {
    val open = rememberOpener()
    Scaffold(
        topBar = { TopAppBar(title = { Text("Feed status") }, navigationIcon = { BackButton(onBack) }) },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 16.dp)) {
            item {
                Text(
                    "${feeds.count { it.error == null }} of ${feeds.size} feeds working at the last check",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(4.dp, 4.dp, 4.dp, 12.dp),
                )
            }
            itemsIndexed(feeds) { i, feed ->
                Segment(i, feeds.size, onClick = { open(feed.url) }) {
                    Text(feed.name, style = MaterialTheme.typography.bodyLarge)
                    Text(
                        feed.error ?: plural(feed.items, "item"),
                        style = MaterialTheme.typography.bodySmall,
                        color = if (feed.error != null) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

/** onBack is null on first start, when there's no server to go back to. */
@Composable
fun ServerScreen(current: String, onBack: (() -> Unit)?, onSave: (String) -> Unit) {
    var address by rememberSaveable { mutableStateOf(current) }
    val context = LocalContext.current
    val version = remember { runCatching { context.packageManager.getPackageInfo(context.packageName, 0).versionName }.getOrNull() }
    Scaffold(
        topBar = { TopAppBar(title = { Text("Server") }, navigationIcon = { onBack?.let { BackButton(it) } }) },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        Column(Modifier.padding(padding).padding(20.dp, 8.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Text("The address of your news server on your tailnet, with its port.", style = MaterialTheme.typography.bodyMedium)
            OutlinedTextField(
                value = address,
                onValueChange = { address = it },
                label = { Text("Server address") },
                placeholder = { Text("http://newsbox:8080") },
                singleLine = true,
                shape = MaterialTheme.shapes.medium,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { if (address.isNotBlank()) onSave(address) }),
                modifier = Modifier.fillMaxWidth(),
            )
            Button(onClick = { onSave(address) }, enabled = address.isNotBlank()) { Text("Save") }
            version?.let {
                Text("Version $it", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

private fun dollars(amount: Double) = String.format(Locale.ENGLISH, "$%.2f", amount)

/** An amount typed in a field: "0,60" works too. Null when it isn't one. */
private fun String.amount() = trim().removePrefix("$").replace(',', '.').toDoubleOrNull()?.takeIf { it >= 0 && it.isFinite() }

@Composable
private fun Hint(text: String, modifier: Modifier = Modifier) {
    Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = modifier)
}

@Composable
private fun Row2(title: String, detail: String, index: Int, count: Int, onClick: () -> Unit) {
    Segment(index, count, onClick = onClick) {
        Text(title, style = MaterialTheme.typography.bodyLarge)
        Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
fun SettingsScreen(
    server: String,
    settings: Settings?,
    error: String?,
    onBack: () -> Unit,
    onRetry: () -> Unit,
    onServer: () -> Unit,
    onInterests: () -> Unit,
    onSources: () -> Unit,
    onPrompts: () -> Unit,
    save: suspend (JSONObject) -> String?,
) {
    var caps by rememberSaveable { mutableStateOf(false) }
    Scaffold(
        topBar = { TopAppBar(title = { Text("Settings") }, navigationIcon = { BackButton(onBack) }) },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 16.dp)) {
            item { Row2("Server", server, 0, 1, onServer) }
            item { SectionLabel("On the server", Modifier.padding(4.dp, 24.dp, 4.dp, 8.dp)) }
            if (error != null) {
                item {
                    Banner(error, Modifier.padding(bottom = 8.dp))
                    OutlinedButton(onClick = onRetry) { Text("Try again") }
                }
            }
            if (settings == null) {
                if (error == null) item { LinearProgressIndicator(Modifier.fillMaxWidth().padding(4.dp, 8.dp)) }
            } else {
                val changed = settings.prompts.count { it.text != it.default }
                val rows = listOf(
                    Triple("Interests", (settings.places.map { it.name } + settings.interests.map { it.name }).joinToString(", ").ifEmpty { "None" }, onInterests),
                    Triple("News sources", plural(settings.sources.size, "feed"), onSources),
                    Triple("Spending caps", "Claude ${dollars(settings.claudeCap)}, Mistral ${dollars(settings.mistralCap)} a day") { caps = true },
                    Triple("Prompts", if (changed == 0) "As they came" else "$changed changed", onPrompts),
                )
                itemsIndexed(rows) { i, (title, detail, open) -> Row2(title, detail, i, rows.size, open) }
            }
        }
    }
    if (caps && settings != null) CapsDialog(settings, onDismiss = { caps = false }, save = save)
}

/** A dialog that changes one item of a list and saves the whole list. It stays open with the reason when the server
 *  or the network turns the change down. */
@Composable
private fun EditDialog(
    title: String,
    canSave: Boolean,
    onDismiss: () -> Unit,
    onSave: suspend () -> String?,
    onDelete: (suspend () -> String?)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val scope = rememberCoroutineScope()
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    fun run(action: suspend () -> String?) {
        busy = true
        error = null
        scope.launch {
            error = action()
            busy = false
            if (error == null) onDismiss()
        }
    }
    AlertDialog(
        onDismissRequest = { if (!busy) onDismiss() },
        title = { Text(title) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                content()
                error?.let { Text(it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.error) }
            }
        },
        confirmButton = { TextButton(onClick = { run(onSave) }, enabled = canSave && !busy) { Text("Save") } },
        dismissButton = {
            Row {
                onDelete?.let { TextButton(onClick = { run(it) }, enabled = !busy) { Text("Delete") } }
                TextButton(onClick = onDismiss, enabled = !busy) { Text("Cancel") }
            }
        },
    )
}

@Composable
private fun CapsDialog(settings: Settings, onDismiss: () -> Unit, save: suspend (JSONObject) -> String?) {
    var claude by rememberSaveable { mutableStateOf(settings.claudeCap.toBigDecimal().stripTrailingZeros().toPlainString()) }
    var mistral by rememberSaveable { mutableStateOf(settings.mistralCap.toBigDecimal().stripTrailingZeros().toPlainString()) }
    EditDialog(
        title = "Spending caps",
        canSave = claude.amount() != null && mistral.amount() != null,
        onDismiss = onDismiss,
        onSave = { save(capsJson(claude.amount()!!, mistral.amount()!!)) },
    ) {
        Hint("The most each may spend in a day, in dollars. Past Claude's cap, Mistral writes; past both, new stories " +
            "wait until the next day to be written.")
        listOf(Triple("Claude (API-equivalent)", claude) { v: String -> claude = v }, Triple("Mistral", mistral) { v: String -> mistral = v })
            .forEach { (label, value, change) ->
                OutlinedTextField(
                    value = value,
                    onValueChange = change,
                    label = { Text(label) },
                    prefix = { Text("$") },
                    isError = value.amount() == null,
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
    }
}

@Composable
fun InterestsScreen(places: List<Place>, interests: List<Interest>, onBack: () -> Unit, save: suspend (JSONObject) -> String?) {
    // The one being changed: its place in its list, or -1 for a new one.
    var place by rememberSaveable { mutableStateOf<Int?>(null) }
    var interest by rememberSaveable { mutableStateOf<Int?>(null) }
    Scaffold(
        topBar = { TopAppBar(title = { Text("Interests") }, navigationIcon = { BackButton(onBack) }) },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 16.dp)) {
            item {
                Hint(
                    "Claude files a new story under the most specific place it's about, and sorts stories into the " +
                        "subjects by their descriptions. News from other places stays out, unless 30 outlets cover it, or " +
                        "5 and it fits a subject. Each subject is a tab, and both are part of the morning report.",
                    Modifier.padding(4.dp, 4.dp, 4.dp, 4.dp),
                )
            }
            item { SectionLabel("Places", Modifier.padding(4.dp, 20.dp, 4.dp, 8.dp)) }
            itemsIndexed(places) { i, p -> Row2(p.name, p.about, i, places.size) { place = i } }
            item { OutlinedButton(onClick = { place = -1 }, modifier = Modifier.padding(top = 8.dp)) { Text("Add place") } }
            item { SectionLabel("Subjects", Modifier.padding(4.dp, 24.dp, 4.dp, 8.dp)) }
            itemsIndexed(interests) { i, it -> Row2(it.name, it.about, i, interests.size) { interest = i } }
            item { OutlinedButton(onClick = { interest = -1 }, modifier = Modifier.padding(top = 8.dp)) { Text("Add subject") } }
        }
    }
    place?.let { i ->
        val current = places.getOrNull(i)
        var name by rememberSaveable(i) { mutableStateOf(current?.name ?: "") }
        var about by rememberSaveable(i) { mutableStateOf(current?.about ?: "") }
        var major by rememberSaveable(i) { mutableStateOf(current?.major?.toString() ?: "3") }
        val sources = major.trim().toIntOrNull()?.takeIf { it in 1..1000 }
        EditDialog(
            title = if (current == null) "New place" else "Place",
            canSave = name.isNotBlank() && about.isNotBlank() && sources != null,
            onDismiss = { place = null },
            onSave = {
                val changed = Place(name.trim(), about.trim(), sources!!, current?.was)
                save(placesJson(if (current == null) places + changed else places.map { if (it == current) changed else it }))
            },
            onDelete = current?.let { { save(placesJson(places - it)) } },
        ) {
            OutlinedTextField(name, { name = it }, label = { Text("Name") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(about, { about = it }, label = { Text("What belongs in it") }, minLines = 2, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(
                major, { major = it },
                label = { Text("Sources a story needs for the morning report") },
                isError = sources == null,
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                modifier = Modifier.fillMaxWidth(),
            )
            Hint(
                if (current == null) "After saving, the stories of the last two days are filed again, which takes a few minutes."
                else "Renaming keeps its feeds and stories. Deleting moves its feeds to Topics.",
            )
        }
    }
    interest?.let { i ->
        val current = interests.getOrNull(i)
        var name by rememberSaveable(i) { mutableStateOf(current?.name ?: "") }
        var about by rememberSaveable(i) { mutableStateOf(current?.about ?: "") }
        EditDialog(
            title = if (current == null) "New subject" else "Subject",
            canSave = name.isNotBlank() && about.isNotBlank(),
            onDismiss = { interest = null },
            onSave = {
                val changed = Interest(name.trim(), about.trim())
                save(interestsJson(if (current == null) interests + changed else interests.map { if (it == current) changed else it }))
            },
            onDelete = current?.let { { save(interestsJson(interests - it)) } },
        ) {
            OutlinedTextField(name, { name = it }, label = { Text("Name") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(about, { about = it }, label = { Text("What belongs in it") }, minLines = 3, modifier = Modifier.fillMaxWidth())
            Hint("After a change, the stories of the last two days are sorted again, which takes a few minutes.")
        }
    }
}

private val leanNames = listOf("" to "None", "left" to "Left", "center" to "Center", "right" to "Right")

@Composable
private fun Choices(label: String, options: List<Pair<String, String>>, selected: String, onSelect: (String) -> Unit) {
    Text(label, style = MaterialTheme.typography.labelLarge)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        options.forEach { (value, text) -> FilterChip(selected = value == selected, onClick = { onSelect(value) }, label = { Text(text) }) }
    }
}

@Composable
fun SourcesScreen(settings: Settings, onBack: () -> Unit, save: suspend (JSONObject) -> String?) {
    val regions = settings.regions + "Topics"
    var region by rememberSaveable { mutableStateOf("All") }
    // The address of the feed being changed, or "" for a new one.
    var editing by rememberSaveable { mutableStateOf<String?>(null) }
    val shown = remember(settings, region) {
        settings.sources.filter { region == "All" || (it.region ?: "Topics") == region }.sortedBy { regions.indexOf(it.region ?: "Topics") }
    }
    Scaffold(
        topBar = { TopAppBar(title = { Text("News sources") }, navigationIcon = { BackButton(onBack) }) },
        floatingActionButton = { ExtendedFloatingActionButton(onClick = { editing = "" }) { Text("Add feed") } },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(bottom = 88.dp)) {
            stickyHeader { TabChips(listOf("All") + regions, region) { region = it } }
            item {
                Hint(
                    "The server uses changes from its next collection, within half an hour. A lean belongs to the outlet, " +
                        "so all its feeds share it.",
                    Modifier.padding(20.dp, 4.dp, 20.dp, 12.dp),
                )
            }
            itemsIndexed(shown, key = { _, source -> source.url }) { i, source ->
                val detail = listOfNotNull(
                    (source.region ?: "Topics").takeIf { region == "All" },
                    if (source.lang == "nl") "Dutch" else "English",
                    source.lean,
                    "opinion only".takeIf { source.opinion },
                ).joinToString(" · ")
                Box(Modifier.padding(horizontal = 16.dp)) {
                    Segment(i, shown.size, onClick = { editing = source.url }) {
                        Text(source.name, style = MaterialTheme.typography.bodyLarge)
                        Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(source.url, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
        }
    }
    editing?.let { url -> SourceDialog(settings, settings.sources.find { it.url == url }, region.takeIf { it in regions }, { editing = null }, save) }
}

@Composable
private fun SourceDialog(settings: Settings, source: Source?, region: String?, onDismiss: () -> Unit, save: suspend (JSONObject) -> String?) {
    // A new feed's language follows what most of its place's feeds are in.
    fun language(region: String) =
        settings.sources.filter { (it.region ?: "Topics") == region }.groupingBy { it.lang }.eachCount().maxByOrNull { it.value }?.key ?: "en"
    var name by rememberSaveable { mutableStateOf(source?.name ?: "") }
    var url by rememberSaveable { mutableStateOf(source?.url ?: "") }
    var where by rememberSaveable { mutableStateOf(source?.region ?: region ?: "Topics") }
    var lang by rememberSaveable { mutableStateOf(source?.lang ?: language(where)) }
    var opinion by rememberSaveable { mutableStateOf(source?.opinion ?: false) }
    // A new feed of an outlet the server already has takes that outlet's lean, unless it's picked here.
    var picked by rememberSaveable { mutableStateOf(source?.let { it.lean ?: "" }) }
    val lean = picked ?: settings.sources.find { it.name == name.trim() }?.lean ?: ""
    EditDialog(
        title = if (source == null) "New feed" else "Feed",
        canSave = name.isNotBlank() && url.isNotBlank(),
        onDismiss = onDismiss,
        onSave = {
            val feed = Source(where.takeIf { it != "Topics" }, name.trim(), url.trim(), lang, opinion, lean.ifEmpty { null })
            val all = if (source == null) settings.sources + feed else settings.sources.map { if (it.url == source.url) feed else it }
            save(sourcesJson(all.map { if (it.name == feed.name) it.copy(lean = feed.lean) else it }))
        },
        onDelete = source?.let { { save(sourcesJson(settings.sources.filter { s -> s.url != it.url })) } },
    ) {
        OutlinedTextField(name, { name = it }, label = { Text("Outlet") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(
            url, { url = it },
            label = { Text("Feed address") },
            supportingText = { Text("An RSS or Atom feed, or an X account as https://x.com/name") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            modifier = Modifier.fillMaxWidth(),
        )
        Choices("Region", (settings.regions + "Topics").map { it to it }, where) {
            where = it
            if (source == null) lang = language(it)
        }
        Choices("Language", listOf("nl" to "Dutch", "en" to "English"), lang) { lang = it }
        Choices("Lean", leanNames, lean) { picked = it }
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.clickable { opinion = !opinion }) {
            Checkbox(checked = opinion, onCheckedChange = { opinion = it })
            Text("Only opinion pieces", style = MaterialTheme.typography.bodyMedium)
        }
    }
}

@Composable
fun PromptsScreen(prompts: List<Prompt>, onBack: () -> Unit, onOpen: (String) -> Unit) {
    Scaffold(
        topBar = { TopAppBar(title = { Text("Prompts") }, navigationIcon = { BackButton(onBack) }) },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 16.dp)) {
            item {
                Hint(
                    "What Claude and Mistral are told. The reply format is added by the server and can't change, so it can " +
                        "still read the answers.",
                    Modifier.padding(4.dp, 4.dp, 4.dp, 12.dp),
                )
            }
            itemsIndexed(prompts) { i, prompt ->
                Row2(prompt.title, if (prompt.text != prompt.default) "Changed" else "As it came", i, prompts.size) { onOpen(prompt.kind) }
            }
        }
    }
}

@Composable
fun PromptScreen(prompt: Prompt, onBack: () -> Unit, save: suspend (JSONObject) -> String?) {
    var text by rememberSaveable(prompt.kind) { mutableStateOf(prompt.text) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(prompt.title) },
                navigationIcon = { BackButton(onBack) },
                actions = {
                    TextButton(onClick = { text = prompt.default }, enabled = text != prompt.default) { Text("Default") }
                    TextButton(
                        onClick = {
                            busy = true
                            error = null
                            scope.launch {
                                error = save(promptJson(prompt.kind, text))
                                busy = false
                                if (error == null) onBack()
                            }
                        },
                        enabled = !busy && text != prompt.text,
                    ) { Text("Save") }
                },
            )
        },
        contentWindowInsets = WindowInsets.safeDrawing,
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding).padding(16.dp, 0.dp, 16.dp, 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Hint(prompt.about)
            error?.let { Banner(it) }
            OutlinedTextField(text, { text = it }, textStyle = MaterialTheme.typography.bodyMedium, modifier = Modifier.fillMaxWidth().weight(1f))
        }
    }
}
