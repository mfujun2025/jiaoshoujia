$(function(){
//下拉菜单
	$(".navlis").hover(function(){
		$(this).children("dl").slideDown("slow");
	},function(){
		$(this).children("dl").slideUp("slow");
	})

// 手机导航	
	$(".openbtn").click(function(){
	    $(".navr").animate({opacity:"1"});
		$(".navul").animate({right:"0px"});
		$(".navr").show();
		$(this).hide();
   });	
	$(".closebtn").click(function(){
	    $(".navr").animate({opacity:"0"});
		$(".navul").animate({right:"-180px"});
		$(".navr").hide();
		$(".openbtn").show();
   });

//搜索框
	$(".img-sear").click(function(){
	  $(".inputs").slideToggle(500);
	});
})



// $(".MainNav .closebtn").click(function(){
//      $(".MainNav").animate({opacity:"0"},500);
// 	 $(".MainNav .nav").animate({right:"-180px"});
// 	 $(".MainNav").hide();
// });	
