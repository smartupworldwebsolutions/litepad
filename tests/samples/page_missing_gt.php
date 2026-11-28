<?php
/**
 * Page template
 */
get_header();
?>

<div id="primary" class="content-area">
	<?php while ( have_posts() ) : the_post(); ?>

	<main id="main" class="site-maid"
		<article id="post-<?php the_ID(); ?>" <?php post_class(); ?>>
			<header class="entry-header">
				<h1><?php the_title(); ?></h1>
			</header>
			<div class="entry-content">
				<?php the_content(); ?>
			</div>
		</article>
	</main>

	<?php endwhile; ?>
</div>
<?php get_footer(); ?>
